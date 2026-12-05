"""Fault injection for the demo and the eval. This is the test harness, NOT the agent: it writes to the cluster
directly and logs as actor 'chaos'. Each fault looks like a normal (bad) deploy, with a change-cause."""
from __future__ import annotations

import argparse, json, subprocess, time
from . import audit
from .config import ROOT, ns
from .kube import kubectl

FAULTS = ["crashloop_config", "oomkilled", "bad_probe", "bad_image", "missing_secret", "dependency_down"]


def _cause(dep: str, text: str):
    kubectl(["-n", ns(), "annotate", f"deploy/{dep}", f"kubernetes.io/change-cause={text}", "--overwrite"], check=True)


def inject(fault: str, service: str = "orders", param: str | None = None) -> dict:
    n = ns()
    if fault == "crashloop_config":
        mode = param or "upi_v2"
        cfg = json.dumps({"payment_mode": mode, "max_cart": 20})
        kubectl(["-n", n, "patch", "configmap", "orders-config", "--type=merge", "-p", json.dumps({"data": {"config.json": cfg}})], check=True)
        kubectl(["-n", n, "rollout", "restart", "deploy/orders"], check=True)
        _cause("orders", f"config: payment_mode {mode}")
        service = "orders"
    elif fault == "oomkilled":
        mb = param or "256"
        kubectl(["-n", n, "set", "env", "deploy/orders", f"CACHE_WARM_MB={mb}"], check=True)
        _cause("orders", f"perf: warm cache {mb} MiB for sale")
        service = "orders"
    elif fault == "bad_probe":
        probe, path = (param or "readinessProbe:/ready").split(":", 1)
        idx = 0
        kubectl(["-n", n, "patch", "deploy", service, "--type=json", "-p",
                 json.dumps([{"op": "replace", "path": f"/spec/template/spec/containers/{idx}/{probe}/httpGet/path", "value": path}])], check=True)
        _cause(service, f"probe: move {probe} to {path}")
    elif fault == "bad_image":
        default = {"orders": "python:3.12-slimm", "web": "nginx:1.27-alpinee", "redis": "redis:7-alpline"}[service]
        image = param or default
        kubectl(["-n", n, "set", "image", f"deploy/{service}", f"{service}={image}"], check=True)
        _cause(service, f"bump image to {image}")
    elif fault == "missing_secret":
        secret = param or "orders-db-v2"
        kubectl(["-n", n, "patch", "deploy", "orders", "--type=json", "-p", json.dumps([
            {"op": "replace", "path": "/spec/template/spec/containers/0/env/2/valueFrom/secretKeyRef/name", "value": secret}])], check=True)
        _cause("orders", f"secrets: read DB password from {secret}")
        service = "orders"
    elif fault == "dependency_down":
        kubectl(["-n", n, "scale", "deploy/redis", "--replicas=0"], check=True)
        service = "redis"
    else:
        raise SystemExit(f"unknown fault {fault}")
    rec = audit.write("chaos", "inject", fault=fault, service=service, param=param)
    return {"fault": fault, "service": service, "param": param, "t": rec["t"]}


def reset() -> None:
    """Back to known good: re-apply manifests (restores config, image, probes, secret refs, replicas), then restart
    orders so it re-reads the restored ConfigMap instead of waiting for the kubelet to sync the volume."""
    n = ns()
    subprocess.run(["kubectl", "apply", "-f", str(ROOT / "k8s" / "app.yaml")], check=True, capture_output=True)
    kubectl(["-n", n, "rollout", "restart", "deploy/orders"])
    subprocess.run([str(ROOT / "scripts" / "deploy_app.sh")], check=True, capture_output=True)
    audit.write("chaos", "reset")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inject"); i.add_argument("fault", choices=FAULTS); i.add_argument("--service", default="orders"); i.add_argument("--param")
    sub.add_parser("reset")
    a = ap.parse_args()
    if a.cmd == "reset":
        reset(); print("reset done")
    else:
        print(json.dumps(inject(a.fault, a.service, a.param)))


if __name__ == "__main__":
    main()
