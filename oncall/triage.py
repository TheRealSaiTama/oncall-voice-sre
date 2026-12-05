"""Investigate one incident. Evidence comes from real kubectl reads. SIE does the narrow jobs:
  GLiClass   -> failure type from logs + events (with an abstain rule)
  reranker   -> which log/event line explains the failure, and which runbook / postmortem matches
  GLiNER     -> pull the key values (config key, memory size, image tag, secret name, host:port) out of that line
  bge-m3     -> first-stage retrieval over runbooks and postmortems
Deterministic code reads the structured fields (exit codes, limits, images, template diff). The two must agree,
otherwise the agent says it is unsure."""
from __future__ import annotations

import re, time, uuid
from dataclasses import dataclass, field, asdict
from typing import Any

from . import audit, corpus, patches
from .config import policy
from .kube import events, last_change, logs, pods, unhealthy, deployments

REASON_MAP = {"OOMKilled": "oomkilled", "ImagePullBackOff": "bad_image", "ErrImagePull": "bad_image",
              "InvalidImageName": "bad_image", "CreateContainerConfigError": "missing_secret"}
LINE_HINT = re.compile(r"(FATAL|ERROR|Error|error|failed|Failed|Back-off|OOM|refused|unreachable|not found|404|503|137)")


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


def collect(dep: str) -> dict:
    t0 = time.time()
    ps = pods(dep)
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
    worst = None
    for p in ps:
        for cs in p.get("status", {}).get("containerStatuses", []):
            w = (cs.get("state", {}).get("waiting") or {}).get("reason")
            lt = (cs.get("lastState", {}).get("terminated") or {})
            if w: facts["reasons"].add(w)
            if lt.get("reason"): facts["reasons"].add(lt["reason"])
            if lt.get("exitCode") is not None: facts["exit_codes"].add(lt["exitCode"])
            facts["pods"].append({"name": p["metadata"]["name"], "ready": cs.get("ready"), "restarts": cs.get("restartCount"),
                                  "waiting": w, "last": lt.get("reason")})
            if not cs.get("ready") and (worst is None or cs.get("restartCount", 0) > worst[1]):
                worst = (p["metadata"]["name"], cs.get("restartCount", 0))
    log_text = ""
    if worst:
        log_text = logs(worst[0], previous=True) or logs(worst[0], previous=False)
    # a not-ready app often says why in its own logs even when the cause is a dependency
    callers = []
    if not ps:                     # nothing running (scaled to zero): read the callers that are not ready
        for d in unhealthy():
            if d["deployment"] != dep:
                callers.append(d["deployment"])
                cp = pods(d["deployment"])
                if cp:
                    log_text += "\n" + logs(cp[0]["metadata"]["name"], previous=False, tail=15)
    facts["callers_not_ready"] = callers
    ev = [e for e in events(30) if any(f" {n}" in e for n in [dep, *callers])]
    facts["reasons"] = sorted(facts["reasons"]); facts["exit_codes"] = sorted(facts["exit_codes"])
    change = last_change(dep)
    return {"facts": facts, "logs": log_text, "events": ev, "change": change, "collect_s": round(time.time() - t0, 2)}


def evidence_text(ev: dict) -> str:
    f = ev["facts"]
    lines = [f"k8s reasons: {', '.join(f['reasons']) or 'none'}; exit codes: {f['exit_codes']}",
             f"memory limit {f['memory_limit']}; image {f['image']}; readiness {f['readiness_path']}; liveness {f['liveness_path']}"]
    lines += [l for l in ev["logs"].splitlines() if LINE_HINT.search(l)][-8:]
    lines += ev["events"][-8:]
    return "\n".join(lines)[:3000]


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


def investigate(sie, dep: str | None = None) -> Diagnosis:
    t0 = time.time()
    dep = dep or pick_target()
    if not dep:
        raise RuntimeError("nothing unhealthy right now")
    ev = collect(dep)
    text = evidence_text(ev)
    th = policy()["thresholds"]
    labels = policy()["failure_types"]

    t1 = time.time()
    ranked = sie.classify(text, labels, instruction="What is the root cause of this Kubernetes incident?")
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
    if cands:
        rr = sie.rerank(labels.get(top, top), {str(i): c for i, c in enumerate(cands)},
                        instruction="Find the log or event line that shows this failure")
        error_line = cands[int(max(rr, key=rr.get))].strip()[:300]
    ents = sie.entities(error_line, ["config key", "config value", "memory size", "container image", "secret name",
                                     "host and port", "http path", "exit code"]) if error_line else []

    cites = corpus.search(sie, f"{top}: {error_line or ''}")
    patch = None if unsure_reason else patches.propose(dep, top, ev["change"], ev["facts"])
    if not unsure_reason and patch is None:
        unsure_reason = "I know the failure type but found no small safe fix"

    d = Diagnosis(id="D" + uuid.uuid4().hex[:5].upper(), deployment=dep, failure_type=None if unsure_reason and score < th["classify_min"] else top,
                  confidence=round(score, 3), ranked=[(k, round(v, 3)) for k, v in ranked[:3]], unsure=bool(unsure_reason),
                  unsure_reason=unsure_reason, error_line=error_line, facts={**ev["facts"], "entities": ents},
                  last_change=ev["change"], citations=cites, patch=patch,
                  timings={"collect_s": ev["collect_s"], "classify_s": round(classify_s, 2), "total_s": round(time.time() - t0, 2)})
    audit.write("agent", "diagnosis", diagnosis=d.id, deployment=dep, failure_type=d.failure_type, confidence=d.confidence,
                unsure=d.unsure, reason=unsure_reason, error_line=error_line, citations=[c["id"] for c in cites],
                patch=patch.describe() if patch else None, timings=d.timings)
    return d
