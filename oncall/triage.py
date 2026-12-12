"""Investigate one incident. Evidence comes from real kubectl reads. SIE does the narrow jobs:
  GLiNER-Decide -> failure type from logs + events (with an abstain rule)
  reranker      -> which log/event line explains the failure, and which runbook / postmortem matches
  GLiNER        -> pull the key values (config key, memory size, image tag, secret name, host:port) out of that line
  bge-m3        -> first-stage retrieval over runbooks and postmortems
Deterministic code reads the structured fields (exit codes, limits, images, template diff). The two must agree,
otherwise the agent says it is unsure."""
from __future__ import annotations

import re, time, uuid
from contextlib import contextmanager
from dataclasses import dataclass, field, asdict
from typing import Any

from . import audit, corpus, patches
from .config import policy
from .kube import events, last_change, logs, pods, unhealthy, deployments

REASON_MAP = {"OOMKilled": "oomkilled", "ImagePullBackOff": "bad_image", "ErrImagePull": "bad_image",
              "InvalidImageName": "bad_image", "CreateContainerConfigError": "missing_secret"}
LINE_HINT = re.compile(r"(FATAL|ERROR|Error|error|failed|Failed|Back-off|OOM|refused|unreachable|not found|404|503|137)")
NOISE_EVENT = re.compile(r"^Normal\s+(Scheduled|Created|Pulled|Started|Killing|SuccessfulCreate|SuccessfulDelete|ScalingReplicaSet)\b")


@dataclass
class Diagnosis:
    id: str
    deployment: str
    failure_type: str | None
    confidence: float
    ranked: list
    unsure: bool
    unsure_reason: str | None
    error_line: str | None
    facts: dict
    last_change: dict
    citations: list
    patch: Any = None
    timings: dict = field(default_factory=dict)

    def spoken(self) -> str:
        """Short English facts the planner turns into Hinglish."""
        if self.unsure:
            return f"Unsure about {self.deployment}: {self.unsure_reason}. Top guesses: {self.ranked[:2]}"
        c = self.citations[0] if self.citations and self.citations[0]["match"] else None
        return (f"{self.deployment}: {self.failure_type} ({self.confidence:.2f}). Error: {self.error_line}. "
                f"Last change: {self.last_change.get('change_cause')}. "
                + (f"Matches {c['id']} '{c['title']}'. " if c else "No matching runbook. ")
                + (f"Proposed fix: {self.patch.describe()} because {self.patch.why}." if self.patch else "No safe fix found."))

    def to_dict(self) -> dict:
        d = asdict(self)
        d["patch"] = self.patch.describe() if self.patch else None
        return d


def pick_target() -> str | None:
    """The unhealthy deployment to look at. A dependency scaled to zero is not 'unhealthy' by itself (0 of 0
    ready), but its callers are, so a replica drift to zero is checked first."""
    from .kube import replica_drift
    zero = [d for d, v in replica_drift().items() if v["to"] == 0]
    if zero:
        return zero[0]
    bad = unhealthy()
    return bad[0]["deployment"] if bad else None


def _relevant_event(line: str, deploy_objs: set[str], active_pods: set[str]) -> bool:
    parts = line.split(None, 3)
    if len(parts) < 3:
        return False
    obj = parts[2].rstrip(":")
    if obj in active_pods or obj in deploy_objs:
        return True
    if any(obj.startswith(f"{d}-") for d in deploy_objs):
        return False  # ignore deleted pods / old ReplicaSets from earlier incidents
    return False


def collect(dep: str) -> dict:
    t0 = time.time()
    raw_ps = pods(dep)
    ps = [p for p in raw_ps if not p["metadata"].get("deletionTimestamp")] or raw_ps
    facts: dict[str, Any] = {"pods": [], "reasons": set(), "exit_codes": set(), "secret_refs": {}}
    spec = next(d for d in deployments() if d["metadata"]["name"] == dep)["spec"]["template"]["spec"]["containers"][0]
    lim = (spec.get("resources", {}).get("limits", {}) or {}).get("memory")
    facts["memory_limit"] = lim
    facts["memory_limit_mi"] = int(lim[:-2]) if lim and lim.endswith("Mi") else None
    facts["image"] = spec.get("image")
    facts["readiness_path"] = (spec.get("readinessProbe", {}).get("httpGet") or {}).get("path")
    facts["liveness_path"] = (spec.get("livenessProbe", {}).get("httpGet") or {}).get("path")
    for e in spec.get("env", []):
        ref = (e.get("valueFrom") or {}).get("secretKeyRef")
        if ref:
            facts["secret_refs"][e["name"]] = ref
    worst_score, worst_name = (-1, -1), None
    bad_reasons, bad_codes = set(), set()
    for p in ps:
        for cs in p.get("status", {}).get("containerStatuses", []):
            w = (cs.get("state", {}).get("waiting") or {}).get("reason")
            lt = (cs.get("lastState", {}).get("terminated") or {})
            restarts = cs.get("restartCount", 0)
            is_bad = (not cs.get("ready")) or bool(w) or restarts > 0
            if w:
                facts["reasons"].add(w)
                if is_bad: bad_reasons.add(w)
            if lt.get("reason"):
                facts["reasons"].add(lt["reason"])
                if not cs.get("ready") or w: bad_reasons.add(lt["reason"])
            if lt.get("exitCode") is not None:
                facts["exit_codes"].add(lt["exitCode"])
                if not cs.get("ready") or w: bad_codes.add(lt["exitCode"])
            facts["pods"].append({"name": p["metadata"]["name"], "ready": cs.get("ready"), "restarts": restarts,
                                  "waiting": w, "last": lt.get("reason")})
            if is_bad:
                cand = (1 if not cs.get("ready") else 0, restarts)
                if cand > worst_score:
                    worst_score, worst_name = cand, p["metadata"]["name"]
    if bad_reasons:
        facts["reasons"] = bad_reasons
    if bad_codes:
        facts["exit_codes"] = bad_codes
    log_text = ""
    candidates = [worst_name] + [p["metadata"]["name"] for p in ps if p["metadata"]["name"] != worst_name] if worst_name else []
    for pname in candidates:
        log_text = logs(pname, previous=True) or logs(pname, previous=False)
        if log_text.strip():
            break
    # a not-ready app often says why in its own logs even when the cause is a dependency
    callers, caller_pods = [], []
    if not ps:                     # nothing running (scaled to zero): read the callers that are not ready
        for d in unhealthy():
            if d["deployment"] != dep:
                callers.append(d["deployment"])
                cp = [p for p in pods(d["deployment"]) if not p["metadata"].get("deletionTimestamp")]
                caller_pods.extend(cp)
                if cp:
                    log_text += "\n" + logs(cp[0]["metadata"]["name"], previous=False, tail=15)
    facts["callers_not_ready"] = callers
    active_pods = {p["metadata"]["name"] for p in ps + caller_pods}
    ev = [e for e in events(40) if _relevant_event(e, {dep, *callers}, active_pods)]
    facts["reasons"] = sorted(facts["reasons"]); facts["exit_codes"] = sorted(facts["exit_codes"])
    change = last_change(dep)
    return {"facts": facts, "logs": log_text, "events": ev, "change": change, "collect_s": round(time.time() - t0, 2)}


def evidence_text(ev: dict) -> str:
    f = ev["facts"]
    bad_pods = [p for p in f.get("pods", []) if not p.get("ready") or p.get("waiting") or p.get("restarts", 0) > 0]
    reasons = sorted({x for p in bad_pods if not p.get("ready") or p.get("waiting")
                      for x in (p.get("waiting"), p.get("last")) if x}) or f["reasons"]
    lines = []
    if not f.get("pods") and f.get("callers_not_ready"):
        lines.append(f"target has 0 pods (scaled down); callers failing readiness: {', '.join(f['callers_not_ready'])}")
    if reasons or f["exit_codes"]:
        lines.append(f"k8s reasons: {', '.join(reasons) or 'none'}; exit codes: {f['exit_codes']}")
    if "OOMKilled" in reasons:
        lines.append(f"memory limit {f['memory_limit']}")
    elif any(r in ("ErrImagePull", "ImagePullBackOff", "InvalidImageName") for r in reasons):
        lines.append(f"image {f['image']}")
    elif not reasons or any("probe failed" in e.lower() for e in ev.get("events", [])):
        lines.append(f"image {f['image']}; readiness {f['readiness_path']}; liveness {f['liveness_path']}")

    bad_names = {p["name"] for p in bad_pods}
    ev_pool = ev.get("events", [])
    if bad_names:
        matched = [e for e in ev_pool if any(f" {n}" in e for n in bad_names)]
        if matched:
            ev_pool = matched

    seen, warns, others = set(), [], []
    for e in ev_pool:
        if NOISE_EVENT.match(e):
            continue
        if reasons and "Readiness probe failed" in e and "connection refused" in e:
            continue
        msg = re.sub(r"^\S+\s+\S+\s+\S+:\s*", "", e)
        kind = e.split()[0]
        if (kind, msg[:80]) in seen:
            continue
        seen.add((kind, msg[:80]))
        (warns if kind == "Warning" else others).append(e)
    lines += (warns or others)[-5:]

    log_lines = [l for l in ev.get("logs", "").splitlines() if LINE_HINT.search(l)]
    if not log_lines:
        log_lines = [l.strip() for l in ev.get("logs", "").splitlines() if l.strip()]
    lines += log_lines[-4:]
    return "\n".join(lines)[:2500]


def rules_guess(ev: dict) -> str | None:
    """No-model baseline: k8s reason fields and plain keywords. Also used as the agreement check."""
    f = ev["facts"]; text = (ev["logs"] + "\n".join(ev["events"])).lower()
    for r in f["reasons"]:
        if r in REASON_MAP:
            return REASON_MAP[r]
    if ev["change"].get("replica_drift") and any(v["to"] == 0 for v in ev["change"]["replica_drift"].values()):
        return "dependency_down"
    if "configerror" in text or "cannot parse" in text:
        return "crashloop_config"
    if "unreachable" in text:
        return "dependency_down"
    if re.search(r"probe failed: http probe failed with statuscode: 404", text):
        return "bad_probe"
    return None


@contextmanager
def _step(name: str):
    """Write investigation_step started/finished around one step, so the console can show progress."""
    audit.write("agent", "investigation_step", step=name, phase="started")
    t = time.time()
    ok = False
    try:
        yield
        ok = True
    finally:
        extra = {} if ok else {"error": True}
        audit.write("agent", "investigation_step", step=name, phase="finished",
                    duration_s=round(max(0.0, time.time() - t), 3), **extra)


def _decide_model(sie) -> str | None:
    """The classifier model that actually answered: the last successful 'decide' call in the SIE client log."""
    for c in reversed(getattr(sie, "log", None) or []):
        if c.get("task") == "decide" and c.get("ok"):
            return c.get("model")
    return (policy().get("models", {}).get("decide") or {}).get("primary")


def investigate(sie, dep: str | None = None) -> Diagnosis:
    t0 = time.time()
    dep = dep or pick_target()
    if not dep:
        raise RuntimeError("nothing unhealthy right now")
    with _step("collect"):
        ev = collect(dep)
    text = evidence_text(ev)
    th = policy()["thresholds"]
    labels = policy()["failure_types"]

    t1 = time.time()
    with _step("classify"):
        ranked = sie.classify(text, labels, task="decide", instruction="What is the root cause of this Kubernetes incident?")
    top, score = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0.0
    guess = rules_guess(ev)
    unsure_reason = None
    if score < th["classify_min"]:
        unsure_reason = f"classifier top score {score:.2f} is below {th['classify_min']}"
    elif score - second < th["classify_margin"]:
        unsure_reason = f"top two failure types are too close ({ranked[0][0]} {score:.2f} vs {ranked[1][0]} {second:.2f})"
    elif guess and guess != top:
        unsure_reason = f"classifier says {top} but the Kubernetes status fields say {guess}"
    classify_s = time.time() - t1

    # which line explains it: rerank candidate lines against the failure description
    cands = [l for l in (ev["logs"].splitlines() + ev["events"]) if LINE_HINT.search(l)][-25:]
    error_line = None
    with _step("error_line"):
        if cands:
            rr = sie.rerank(labels.get(top, top), {str(i): c for i, c in enumerate(cands)},
                            instruction="Find the log or event line that shows this failure")
            error_line = cands[int(max(rr, key=rr.get))].strip()[:300]
    with _step("entities"):
        ents = sie.entities(error_line, ["config key", "config value", "memory size", "container image", "secret name",
                                         "host and port", "http path", "exit code"]) if error_line else []

    with _step("cite"):
        cites = corpus.search(sie, f"{top}: {error_line or ''}")
    with _step("propose"):
        patch = None if unsure_reason else patches.propose(dep, top, ev["change"], ev["facts"])
    if not unsure_reason and patch is None:
        unsure_reason = "I know the failure type but found no small safe fix"

    d = Diagnosis(id="D" + uuid.uuid4().hex[:5].upper(), deployment=dep, failure_type=None if unsure_reason and score < th["classify_min"] else top,
                  confidence=round(score, 3), ranked=[(k, round(v, 3)) for k, v in ranked[:3]], unsure=bool(unsure_reason),
                  unsure_reason=unsure_reason, error_line=error_line, facts={**ev["facts"], "entities": ents},
                  last_change=ev["change"], citations=cites, patch=patch,
                  timings={"collect_s": ev["collect_s"], "classify_s": round(classify_s, 2), "total_s": round(time.time() - t0, 2)})
    audit.write("agent", "diagnosis", diagnosis=d.id, deployment=dep, failure_type=d.failure_type, confidence=d.confidence,
                unsure=d.unsure, reason=unsure_reason, error_line=error_line,
                ranked=[[k, v] for k, v in d.ranked], model=_decide_model(sie), rules_guess=guess, entities=ents,
                last_change=ev["change"],
                citations=[{"id": c["id"], "title": c.get("title"), "score": c.get("score"), "match": c.get("match")}
                           for c in cites],
                patch=patch.describe() if patch else None, timings=d.timings)
    return d
