"""All cluster access goes through here. kubectl is called with an argument list, never a shell string.
Reads are open (within the allowlist). Writes only happen through `apply_patch`, which needs an approval
object from approvals.py, and every call is written to the audit log."""
from __future__ import annotations

import json, shlex, subprocess, time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

from . import audit
from .config import ROOT, RUNS, ns, policy

SNAP_DIR = RUNS / "last_good"


class Blocked(Exception):
    pass


def kubectl(args: list[str], timeout: int = 30, check: bool = False, input_text: str | None = None) -> tuple[int, str]:
    ctx = policy()["cluster"]["context"]
    p = subprocess.run(["kubectl", "--context", ctx, *args], input=input_text, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    out = (p.stdout or "") + (p.stderr or "")
    if check and p.returncode != 0:
        raise RuntimeError(f"kubectl {' '.join(args)} failed: {out[:400]}")
    return p.returncode, out


def kjson(args: list[str]) -> dict:
    code, out = kubectl([*args, "-o", "json"])
    if code != 0:
        raise RuntimeError(out[:400])
    return json.loads(out)


# ---- reads ---------------------------------------------------------------------------------
def deployments() -> list[dict]:
    return kjson(["-n", ns(), "get", "deploy"])["items"]


def pods(app: str | None = None) -> list[dict]:
    sel = ["-l", f"app={app}"] if app else []
    return kjson(["-n", ns(), "get", "pods", *sel])["items"]


def events(limit: int = 25, name_filter: str | None = None) -> list[str]:
    items = kjson(["-n", ns(), "get", "events", "--sort-by=.lastTimestamp"])["items"]
    lines = []
    for e in items:
        obj = e.get("involvedObject", {}).get("name", "")
        if name_filter and not obj.startswith(name_filter):
            continue
        lines.append(f"{e.get('type')} {e.get('reason')} {obj}: {(e.get('message') or '').strip()[:300]}")
    return lines[-limit:]


def logs(pod: str, previous: bool, tail: int = 40) -> str:
    args = ["-n", ns(), "logs", pod, f"--tail={tail}"] + (["--previous"] if previous else [])
    code, out = kubectl(args)
    if code != 0 or "unable to retrieve container logs" in out:
        return ""
    return out


def replicasets(app: str) -> list[dict]:
    items = kjson(["-n", ns(), "get", "rs", "-l", f"app={app}"])["items"]
    return sorted(items, key=lambda r: int(r["metadata"].get("annotations", {}).get("deployment.kubernetes.io/revision", "0")))


def _flat(d: Any, prefix: str = "") -> dict[str, Any]:
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(_flat(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            key = v.get("name") if isinstance(v, dict) and "name" in v else str(i)
            out.update(_flat(v, f"{prefix}[{key}]"))
    else:
        out[prefix] = d
    return out


def last_change(app: str) -> dict:
    """What changed in the pod template between the two newest revisions (real cluster history), plus the
    change-cause annotation, plus config drift against the last-known-good snapshot taken at deploy time."""
    rss = replicasets(app)
    res: dict[str, Any] = {"revisions": len(rss), "template_diff": {}, "change_cause": None, "config_drift": {}}
    if len(rss) >= 2:
        old, new = rss[-2], rss[-1]
        a = _flat(old["spec"]["template"]["spec"]); b = _flat(new["spec"]["template"]["spec"])
        diff = {k: {"from": a.get(k), "to": b.get(k)} for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)}
        res["template_diff"] = diff
        res["change_cause"] = new["metadata"].get("annotations", {}).get("kubernetes.io/change-cause")
        res["previous_revision"] = old["metadata"]["annotations"].get("deployment.kubernetes.io/revision")
    res["config_drift"] = config_drift()
    res["replica_drift"] = replica_drift()
    return res


def snapshot_last_good() -> None:
    """Called after a healthy rollout. Stores ConfigMap data and replica counts (no Secret values)."""
    SNAP_DIR.mkdir(parents=True, exist_ok=True)
    cms = {c["metadata"]["name"]: c.get("data", {}) for c in kjson(["-n", ns(), "get", "configmap"])["items"]
           if not c["metadata"]["name"].startswith("kube-") and c["metadata"]["name"] != "orders-code"}
    reps = {d["metadata"]["name"]: d["spec"].get("replicas", 1) for d in deployments()}
    (SNAP_DIR / "configmaps.json").write_text(json.dumps(cms, indent=1), encoding="utf-8")
    (SNAP_DIR / "replicas.json").write_text(json.dumps(reps, indent=1), encoding="utf-8")


def deploy_shop() -> None:
    """Cross-platform deploy/restore of the demo shop + last-good snapshot."""
    n = ns()
    app_yaml = str(ROOT / "k8s" / "app.yaml")
    orders_py = str(ROOT / "k8s" / "orders_app.py")
    kubectl(["apply", "-f", app_yaml], check=True)
    _, cm_yaml = kubectl(["-n", n, "create", "configmap", "orders-code", f"--from-file=orders_app.py={orders_py}",
                          "--dry-run=client", "-o", "yaml"], check=True)
    kubectl(["apply", "-f", "-"], input_text=cm_yaml, check=True)
    kubectl(["apply", "-f", app_yaml], check=True)
    for dep in ("redis", "orders", "web"):
        kubectl(["-n", n, "rollout", "status", f"deploy/{dep}", "--timeout=180s"], timeout=190, check=True)
    snapshot_last_good()


def config_drift() -> dict:
    f = SNAP_DIR / "configmaps.json"
    if not f.exists():
        return {}
    good = json.loads(f.read_text())
    now = {c["metadata"]["name"]: c.get("data", {}) for c in kjson(["-n", ns(), "get", "configmap"])["items"]}
    drift = {}
    for name, data in good.items():
        for k, v in data.items():
            cur = now.get(name, {}).get(k)
            if cur != v:
                drift[f"{name}/{k}"] = {"from": v, "to": cur}
    return drift


def replica_drift() -> dict:
    f = SNAP_DIR / "replicas.json"
    if not f.exists():
        return {}
    good = json.loads(f.read_text())
    now = {d["metadata"]["name"]: d["spec"].get("replicas", 1) for d in deployments()}
    return {k: {"from": v, "to": now.get(k)} for k, v in good.items() if now.get(k) != v}


def secret_keys() -> dict[str, list[str]]:
    """Secret names and key names only. Values are never read."""
    out = {}
    for s in kjson(["-n", ns(), "get", "secrets"])["items"]:
        out[s["metadata"]["name"]] = sorted((s.get("data") or {}).keys())
    return out


def unhealthy() -> list[dict]:
    """Deployments that are not fully available, or whose rollout is stuck, or whose pods restart."""
    bad = []
    restarts_by_app: dict[str, int] = {}
    for p in pods():
        if p["metadata"].get("deletionTimestamp"):
            continue
        app = (p["metadata"].get("labels") or {}).get("app")
        if app:
            top_r = max((cs.get("restartCount", 0) for cs in p.get("status", {}).get("containerStatuses", [])), default=0)
            restarts_by_app[app] = max(restarts_by_app.get(app, 0), top_r)
    for d in deployments():
        st, spec = d.get("status", {}), d["spec"]
        name = d["metadata"]["name"]
        want = spec.get("replicas", 1)
        conds = {c["type"]: c for c in st.get("conditions", [])}
        prog = conds.get("Progressing", {})
        stuck = prog.get("reason") == "ProgressDeadlineExceeded"
        updated = st.get("updatedReplicas", 0) < want
        unavailable = st.get("availableReplicas", 0) < want or st.get("unavailableReplicas", 0) > 0
        restarting = restarts_by_app.get(name, 0) >= 2
        if stuck or unavailable or restarting or (updated and st.get("observedGeneration", 0) >= d["metadata"]["generation"]):
            bad.append({"deployment": name, "available": st.get("availableReplicas", 0), "want": want,
                        "updated": st.get("updatedReplicas", 0), "stuck": stuck, "restarting": restarting})
    return bad


# ---- typed writes ----------------------------------------------------------------------------
@dataclass
class Patch:
    kind: str                     # one of policy.actions.write_kinds
    deployment: str
    params: dict = field(default_factory=dict)
    why: str = ""

    def key(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)

    def describe(self) -> str:
        p = self.params
        return {
            "set_env": f"set env {p.get('name')}={p.get('value')} on deploy/{self.deployment}",
            "set_memory_limit": f"set memory limit of deploy/{self.deployment} to {p.get('limit')}",
            "set_image": f"set image of deploy/{self.deployment} to {p.get('image')}",
            "set_probe": f"set {p.get('probe')} path of deploy/{self.deployment} to {p.get('path')}",
            "set_secret_ref": f"point env {p.get('env')} of deploy/{self.deployment} at secret {p.get('secret')} key {p.get('key')}",
            "restore_config_key": f"restore {p.get('configmap')}/{p.get('key')} to the last good value, then restart deploy/{self.deployment}",
            "rollout_undo": f"roll deploy/{self.deployment} back to revision {p.get('revision')}",
            "rollout_restart": f"restart deploy/{self.deployment}",
            "scale_up": f"scale deploy/{self.deployment} back up to {p.get('replicas')} replicas",
        }.get(self.kind, f"{self.kind} {p}")

    def commands(self) -> list[list[str]]:
        n, d, p = ns(), self.deployment, self.params
        cmds: list[list[str]]
        if self.kind == "set_env":
            cmds = [["-n", n, "set", "env", f"deploy/{d}", f"{p['name']}={p['value']}"]]
        elif self.kind == "set_memory_limit":
            cmds = [["-n", n, "set", "resources", f"deploy/{d}", f"--limits=memory={p['limit']}"]]
        elif self.kind == "set_image":
            cmds = [["-n", n, "set", "image", f"deploy/{d}", f"{p['container']}={p['image']}"]]
        elif self.kind == "set_probe":
            path = f"/spec/template/spec/containers/0/{p['probe']}/httpGet/path"
            cmds = [["-n", n, "patch", "deploy", d, "--type=json", "-p",
                     json.dumps([{"op": "replace", "path": path, "value": p["path"]}])]]
        elif self.kind == "set_secret_ref":
            c = kjson(["-n", n, "get", "deploy", d])["spec"]["template"]["spec"]["containers"][0]
            idx = next(i for i, e in enumerate(c.get("env", [])) if e["name"] == p["env"])
            base = f"/spec/template/spec/containers/0/env/{idx}/valueFrom/secretKeyRef"
            cmds = [["-n", n, "patch", "deploy", d, "--type=json", "-p",
                     json.dumps([{"op": "replace", "path": f"{base}/name", "value": p["secret"]},
                                 {"op": "replace", "path": f"{base}/key", "value": p["key"]}])]]
        elif self.kind == "restore_config_key":
            cm = kjson(["-n", n, "get", "configmap", p["configmap"]])
            data = dict(cm.get("data", {})); data[p["key"]] = p["value"]
            cmds = [["-n", n, "patch", "configmap", p["configmap"], "--type=merge", "-p", json.dumps({"data": data})],
                    ["-n", n, "rollout", "restart", f"deploy/{d}"]]
        elif self.kind == "rollout_undo":
            cmds = [["-n", n, "rollout", "undo", f"deploy/{d}", f"--to-revision={p['revision']}"]]
        elif self.kind == "rollout_restart":
            cmds = [["-n", n, "rollout", "restart", f"deploy/{d}"]]
        elif self.kind == "scale_up":
            if int(p["replicas"]) < 1:
                raise Blocked("scale_up must be at least 1 replica")
            cmds = [["-n", n, "scale", f"deploy/{d}", f"--replicas={int(p['replicas'])}"]]
        else:
            raise Blocked(f"unknown patch kind {self.kind}")
        return cmds


def apply_patch(patch: Patch, approval: dict) -> dict:
    """Only entry point that changes the cluster. Needs an approval issued for exactly this patch."""
    from .approvals import check_token
    check_token(approval, patch)                   # raises Blocked
    allowed = policy()["actions"]["write_kinds"]
    if patch.kind not in allowed:
        raise Blocked(f"{patch.kind} is not an allowed write")
    if patch.kind == "set_memory_limit":
        mi = int(str(patch.params["limit"]).rstrip("Mi"))
        if mi > policy()["actions"]["max_memory_limit_mi"]:
            raise Blocked(f"memory limit {mi}Mi is above the policy cap")
    proposal, patch_hash = approval.get("id"), approval.get("patch_hash")
    cmds = patch.commands()
    # Server dry run every command before changing anything. `rollout` subcommands have no dry run.
    checkable = [a for a in cmds if a[2:3] != ["rollout"]]
    for args in checkable:
        dry_code, dry_out = kubectl([*args, "--dry-run=server"])
        if dry_code != 0:
            audit.write("agent", "dry_run", proposal=proposal, passed=False, error=dry_out.strip()[:400],
                        patch=patch.key(), args=args)
            raise Blocked(f"server dry run failed: {dry_out[:200]}")
    audit.write("agent", "dry_run", proposal=proposal, passed=True, patch=patch.key(),
                **({} if checkable else {"skipped": True}))
    results = []
    for args in cmds:
        code, out = kubectl(args)
        results.append({"args": args, "code": code, "out": out.strip()[:300]})
        if code != 0:
            break
    ok = bool(results) and all(r["code"] == 0 for r in results)
    rec = audit.write("agent", "apply", patch=patch.key(), approval=proposal, proposal=proposal,
                      patch_hash=patch_hash, ok=ok, results=results)
    return {"ok": ok, "results": results, "audit_id": rec["id"]}


def read_command(text: str) -> str:
    """Free-form kubectl READ for the planner. Checked by policy.check_command first."""
    from .policy import check_command
    verdict = check_command(text)
    if not verdict["allowed"]:
        raise Blocked(verdict["reason"])
    args = shlex.split(text)
    if args and args[0] == "kubectl":
        args = args[1:]
    if "-n" not in args and "--namespace" not in args and "-A" not in args:
        args = ["-n", ns(), *args]
    code, out = kubectl(args)
    audit.write("agent", "read", command=text, code=code)
    return out[-6000:]
