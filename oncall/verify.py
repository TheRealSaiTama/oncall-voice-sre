"""'The model said it is fixed' does not count. Fixed means: rollout complete, every pod Ready, restart counts flat
for a window, and the SLO probe through the web front door passes."""
from __future__ import annotations

import socket, subprocess, time, urllib.request
from . import audit
from .config import ns, policy
from .kube import kubectl, pods


def _restarts(app: str) -> dict[str, int]:
    """Restart count per live pod (terminating pods from the old ReplicaSet are ignored)."""
    return {p["metadata"]["name"]: sum(cs.get("restartCount", 0) for cs in p.get("status", {}).get("containerStatuses", []))
            for p in pods(app) if not p["metadata"].get("deletionTimestamp")}


def _all_ready(app: str) -> tuple[bool, list[str]]:
    probs = []
    ps = [p for p in pods(app) if not p["metadata"].get("deletionTimestamp")]
    for p in ps:
        for cs in p.get("status", {}).get("containerStatuses", []):
            if not cs.get("ready"):
                w = (cs.get("state", {}).get("waiting") or {}).get("reason") or "not ready"
                probs.append(f"{p['metadata']['name']}: {w}")
    return (bool(ps) and not probs), probs


def _free_port() -> int:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); return port


PROGRESS_EVERY = 5     # verify_progress granularity: every 5 s of the restart window, every 5 SLO requests


def _progress(check: str, done: int, of: int, proposal: str | None) -> None:
    audit.write("agent", "verify_progress", check=check, done=done, of=of, proposal=proposal)


def slo_probe(n: int | None = None, on_progress=None) -> dict:
    """`on_progress(sent, n)` is called every PROGRESS_EVERY requests and after the last one."""
    cfg = policy()["cluster"]["slo"]
    n = n or cfg["requests"]
    port = _free_port()
    pf = subprocess.Popen(["kubectl", "--context", policy()["cluster"]["context"], "-n", ns(), "port-forward",
                           "svc/web", f"{port}:80"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(30):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.3).close(); break
            except OSError:
                time.sleep(0.2)
        lat, ok = [], 0
        for i in range(n):
            t0 = time.time()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/orders", timeout=3) as r:
                    ok += r.status == 200
            except Exception:
                pass
            lat.append((time.time() - t0) * 1000)
            if on_progress and ((i + 1) % PROGRESS_EVERY == 0 or i + 1 == n):
                on_progress(i + 1, n)
        lat.sort()
        p95 = lat[int(0.95 * (len(lat) - 1))]
        res = {"requests": n, "success": ok / n, "p95_ms": round(p95, 1),
               "pass": ok / n >= cfg["min_success"] and p95 <= cfg["p95_ms"]}
    finally:
        pf.terminate()
    return res


def verify(app: str, timeout_s: int | None = None, proposal: str | None = None) -> dict:
    """`proposal` is the proposal this run verifies (passed by apply_fix). A standalone verify records None, so it
    can never count as recovery for a fix. Writes verify_progress while it runs and one verify record at the end."""
    th = policy()["thresholds"]
    timeout_s = timeout_s or th["verify_timeout_s"]
    t0 = time.time()
    code, out = kubectl(["-n", ns(), "rollout", "status", f"deploy/{app}", f"--timeout={timeout_s}s"], timeout=timeout_s + 10)
    rollout_ok = code == 0
    _progress("rollout", int(rollout_ok), 1, proposal)
    ready, probs = _all_ready(app)
    _progress("pods_ready", int(ready), 1, proposal)
    r1 = _restarts(app)
    window = int(th["restarts_window_s"])
    elapsed = 0
    while elapsed < window:
        step = min(PROGRESS_EVERY, window - elapsed)
        time.sleep(step)
        elapsed += step
        _progress("restarts", elapsed, window, proposal)
    r2 = _restarts(app)
    ready2, probs2 = _all_ready(app)
    slo = slo_probe(on_progress=lambda sent, n: _progress("slo", sent, n, proposal))
    same = set(r1) & set(r2)
    flat = bool(same) and all(r1[p] == r2[p] for p in same)
    checks = {"rollout_complete": rollout_ok, "pods_ready": ready and ready2, "restarts_flat": flat, "slo": slo["pass"]}
    res = {"healthy": all(checks.values()), "checks": checks, "slo": slo, "problems": probs2 or probs,
           "restarts": [r1, r2], "seconds": round(time.time() - t0, 1), "rollout_out": out.strip()[-200:]}
    audit.write("agent", "verify", deployment=app, proposal=proposal, **{k: v for k, v in res.items() if k != "rollout_out"})
    return res
