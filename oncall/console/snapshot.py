"""System snapshot for the console's standby screen (Requirement 1, design "Snapshot builder").

One kubectl read of deployments and one of pods per call. Everything else comes from files: runs/doctor.json for
model probes, eval/results/ for evaluation summaries, and the reducer's views for incidents. A failing kubectl
marks the cluster unreachable instead of failing the request (Requirement 1.6). The result goes through redact().
"""
from __future__ import annotations

import json, os, re, time
from pathlib import Path
from typing import Any

from ..config import ROOT, RUNS, ns, policy
from .reducer import open_incident
from .redact import KEYS, redact

DOCTOR_FILE = RUNS / "doctor.json"            # same file oncall.cli doctor writes (cli.DOCTOR_FILE)
RESULTS_DIR = ROOT / "eval" / "results"
RECENT_LIMIT = 10
_EVAL_RE = re.compile(r"^(?P<mode>.+)-test-(?P<ts>\d+)\.json$")
_RETRIEVAL_RE = re.compile(r"^retrieval-(?P<ts>\d+)\.json$")
_EVAL_FIELDS = ("mode", "split", "n", "correct", "unsure", "confident_wrong", "median_s")


def build_snapshot(views: dict, *, log_errors: int = 0, now: float | None = None) -> dict:
    """`views` is the output of reducer.reduce. Never raises for cluster or file problems."""
    now = time.time() if now is None else now
    cluster_ok, services = _services()
    open_view = open_incident(views)
    snap = {
        "cluster_ok": cluster_ok,
        "namespace": ns(),
        "services": services,
        "keys": {k: "SET" if os.environ.get(k) else "MISSING" for k in KEYS},
        "models": _models(),
        "eval": _eval(),
        "retrieval": _retrieval(),
        "recent_incidents": _recent(views),
        "open_incident": open_view.to_dict() if open_view is not None else None,
        "chaos_enabled": os.environ.get("ONCALL_CONSOLE_CHAOS") == "1",
        "log_errors": log_errors,
        "generated_at": now,
    }
    return redact(snap)


# ---- services --------------------------------------------------------------------------------
def health(desired: int, ready: int) -> str:
    if ready == 0:
        return "down"
    return "healthy" if ready == desired and desired > 0 else "degraded"


def _services() -> tuple[bool, list[dict]]:
    try:
        from .. import kube                  # lazy: importing this module must not need the cluster
        deps, pods = kube.deployments(), kube.pods()
        return True, [_service(d, pods) for d in deps]
    except Exception:
        return False, []


def _service(dep: dict, pods: list[dict]) -> dict:
    meta, spec, status = dep.get("metadata", {}), dep.get("spec", {}), dep.get("status", {}) or {}
    name = meta.get("name")
    want = (spec.get("selector") or {}).get("matchLabels") or {"app": name}
    containers = ((spec.get("template") or {}).get("spec") or {}).get("containers") or []
    desired = spec.get("replicas", 1)
    desired = 1 if desired is None else int(desired)
    ready = int(status.get("readyReplicas") or 0)
    mine = []
    for p in pods:
        pm = p.get("metadata", {})
        if pm.get("deletionTimestamp"):
            continue
        labels = pm.get("labels") or {}
        if all(labels.get(k) == v for k, v in want.items()):
            css = (p.get("status") or {}).get("containerStatuses") or []
            mine.append({"name": pm.get("name"), "ready": bool(css) and all(cs.get("ready") is True for cs in css),
                         "restarts": sum(int(cs.get("restartCount") or 0) for cs in css)})
    return {"name": name, "image": containers[0].get("image") if containers else None, "desired": desired,
            "ready": ready, "pods": mine, "health": health(desired, ready)}


# ---- models ----------------------------------------------------------------------------------
def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _models() -> list[dict]:
    doctor = _read_json(DOCTOR_FILE)
    probed = doctor.get("models") if isinstance(doctor, dict) else None
    probed = probed if isinstance(probed, dict) else {}
    out = []
    for task, cfg in (policy().get("models") or {}).items():
        row = {"task": task, "model": (cfg or {}).get("primary"), "status": "not probed",
               "ok": None, "ms": None, "probed_at": None}
        p = probed.get(task)
        if isinstance(p, dict):
            row.update(status="probed", ok=p.get("ok") is True, ms=p.get("ms"), probed_at=p.get("probed_at"))
        out.append(row)
    return out


# ---- eval ------------------------------------------------------------------------------------
def _newest(pattern: re.Pattern, key: str | None = None) -> dict[str | None, Path]:
    """Newest file per `key` group (or one overall when key is None), by the numeric timestamp in the name."""
    best: dict[str | None, tuple[int, Path]] = {}
    try:
        files = list(RESULTS_DIR.iterdir())
    except OSError:
        return {}
    for f in files:
        m = pattern.match(f.name)
        if not m or not f.is_file():
            continue
        g, ts = (m.group(key) if key else None), int(m.group("ts"))
        if g not in best or ts > best[g][0]:
            best[g] = (ts, f)
    return {g: f for g, (_, f) in best.items()}


def _eval() -> list[dict]:
    out = []
    for mode, f in sorted(_newest(_EVAL_RE, "mode").items()):
        data = _read_json(f)
        summary = data.get("summary") if isinstance(data, dict) else None
        row: dict[str, Any] = {k: None for k in _EVAL_FIELDS}
        if isinstance(summary, dict):
            row.update({k: summary.get(k) for k in _EVAL_FIELDS})
        else:
            row["error"] = "unreadable result file"
        row.update(mode=mode, split="test", file=f.name)
        out.append(row)
    return out


def _retrieval() -> dict | None:
    f = _newest(_RETRIEVAL_RE).get(None)
    if f is None:
        return None
    data = _read_json(f)
    if not isinstance(data, dict):
        return {"file": f.name, "error": "unreadable result file"}
    return {"file": f.name, "used_sie": data.get("used_sie"), "total": data.get("total"), "by_lang": data.get("by_lang")}


# ---- incidents -------------------------------------------------------------------------------
def checks_line(verify: dict | None) -> str | None:
    """'rollout ✓ ready ✓ restarts ✓ slo 20/20' from one verify record of the reducer view."""
    if not verify:
        return None
    c = verify.get("checks") or {}
    mark = lambda k: "✓" if c.get(k) is True else "✗"
    parts = [f"rollout {mark('rollout_complete')}", f"ready {mark('pods_ready')}", f"restarts {mark('restarts_flat')}"]
    slo = verify.get("slo")
    if isinstance(slo, dict) and isinstance(slo.get("requests"), int) and isinstance(slo.get("success"), (int, float)):
        parts.append(f"slo {round(slo['success'] * slo['requests'])}/{slo['requests']}")
    else:
        parts.append(f"slo {mark('slo')}")
    return " ".join(parts)


def _start(v) -> float:
    return v.started if isinstance(v.started, (int, float)) else float("-inf")


def _recent(views: dict) -> list[dict]:
    closed = sorted((v for v in views.values() if v.closed is not None), key=_start, reverse=True)[:RECENT_LIMIT]
    out = []
    for v in closed:
        d = v.diagnosis or {}
        dt = d.get("t")
        detect = round(dt - v.started, 1) if isinstance(dt, (int, float)) and isinstance(v.started, (int, float)) else None
        out.append({"id": v.id, "fault": d.get("failure_type"), "started": v.started, "detect_s": detect,
                    "outcome": v.outcome, "checks": checks_line(v.verifies[-1] if v.verifies else None)})
    return out
