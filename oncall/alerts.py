"""Alert rule, like a Prometheus rule with `for: 30s`: a deployment unavailable or stuck for 30s, or a pod
waiting in a known bad state, or restarting. Fires once per incident and returns what fired."""
from __future__ import annotations

import time
from . import audit
from .kube import pods, replica_drift, unhealthy

BAD_WAITING = {"CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull", "CreateContainerConfigError", "InvalidImageName"}


_FIRST_SEEN: dict = {}


def firing(for_s: int = 30, _first_seen: dict = _FIRST_SEEN) -> dict | None:
    now = time.time()
    bad = {b["deployment"]: b for b in unhealthy()}
    zero = [d for d, v in replica_drift().items() if v["to"] == 0]
    for name in list(bad) + zero:
        _first_seen.setdefault(name, now)
    for name in list(_first_seen):
        if name not in bad and name not in zero:
            _first_seen.pop(name)
    for name, since in _first_seen.items():
        if name in zero and bad:
            return {"deployment": name, "why": f"{name} scaled to 0, callers not ready: {list(bad)}", "since": since}
        if name not in bad:
            continue
        states = [((cs.get("state", {}).get("waiting") or {}).get("reason"), cs.get("restartCount", 0))
                  for p in pods(name) if not p["metadata"].get("deletionTimestamp")
                  for cs in p.get("status", {}).get("containerStatuses", [])]
        hard = [s for s, r in states if s in BAD_WAITING] or [r for s, r in states if r >= 2]
        if (hard and now - since >= 10 and states) or now - since >= for_s:
            return {"deployment": name, "why": f"{name} unavailable for {int(now - since)}s, states {states}", "since": since}
    return None


def wait_for_alert(timeout_s: int = 180, poll_s: float = 3.0) -> dict | None:
    _FIRST_SEEN.clear()          # a new incident starts a new clock
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        a = firing()
        if a:
            audit.write("alertmanager", "alert_fired", **a)
            return a
        time.sleep(poll_s)
    return None
