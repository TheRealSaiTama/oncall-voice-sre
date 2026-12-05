"""CLI entry points for local doctor checks, demo deployment, live investigation, and health verification.
Usage:
  python -m oncall.cli doctor
  python -m oncall.cli deploy
  python -m oncall.cli investigate [--deployment orders]
  python -m oncall.cli verify orders
"""
from __future__ import annotations

import argparse, io, json, os, wave

from .config import policy
from .kube import deploy_shop, kubectl
from .sie import Sie
from .triage import investigate
from .verify import verify


def _silent_wav(seconds: float = 0.5, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * int(seconds * sample_rate))
    return buf.getvalue()


def run_doctor(sie: Sie | None = None) -> dict:
    env_status = {k: ("SET" if os.environ.get(k) else "MISSING")
                  for k in ("SIE_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "SARVAM_API_KEY")}
    try:
        k_code, k_out = kubectl(["cluster-info"], timeout=10)
        cluster_ok = k_code == 0
    except OSError as e:
        cluster_ok, k_out = False, str(e)

    models_out: dict[str, dict] = {}
    if not os.environ.get("SIE_API_KEY") and not os.environ.get("SIE_BASE_URL") and sie is None:
        return {"env": env_status, "cluster_ok": cluster_ok,
                "cluster_msg": k_out.strip()[:200], "models": models_out,
                "error": "SIE_API_KEY not set in environment or .env"}

    client = sie or Sie()
    probes = [
        ("classify", lambda: client.classify(
            "OOMKilled exit code 137 on container orders (memory limit 128Mi)",
            policy()["failure_types"],
            instruction="What is the root cause of this Kubernetes incident?",
        )),
        ("safety_cls", lambda: client.classify(
            "kubectl get pods -n shop",
            {"read": "read-only inspection", "destructive": "delete pods or namespace"},
        )),
        ("decide", lambda: client.decide(
            "orders container terminated with OOMKilled",
            {"oomkilled": "memory limit exceeded", "bad_image": "cannot pull image"},
            instruction="Pick the failure type",
        )),
        ("ner", lambda: client.entities(
            "CACHE_WARM_MB=256 caused OOMKilled exit 137 on deploy/orders",
            ["config key", "memory size", "exit code"],
        )),
        ("embed", lambda: client.embed(["OOMKilled pods exit code 137"])),
        ("rerank", lambda: client.rerank(
            "OOMKilled container exit 137",
            {"RB-002": "OOMKilled pods: check recent cache or memory limit change",
             "RB-005": "ImagePullBackOff: verify image repository and tag"},
            instruction="Find the matching runbook",
        )),
        ("guard", lambda: client.guard("kubectl get pods -n shop")),
        ("llm", lambda: client.chat_text(
            "Reply in one short sentence.",
            "Say ok if ready.",
            max_tokens=32,
        )),
        ("stt", lambda: client.transcribe(_silent_wav(), fmt="wav", language="hi")),
    ]

    for task, fn in probes:
        before = len(client.log)
        try:
            res = fn()
            rec = client.log[-1] if len(client.log) > before else {}
            models_out[task] = {
                "ok": True,
                "model": rec.get("model"),
                "ms": rec.get("ms"),
                "fallback": rec.get("fallback", False),
                "preview": str(res)[:120],
            }
        except Exception as e:
            rec = client.log[-1] if len(client.log) > before else {}
            models_out[task] = {
                "ok": False,
                "model": rec.get("model") or policy()["models"].get(task, {}).get("primary"),
                "ms": rec.get("ms"),
                "error": str(e)[:200],
            }

    return {"env": env_status, "cluster_ok": cluster_ok, "models": models_out, "summary": client.summary()}


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m oncall.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor", help="Check env keys, cluster connectivity, and one live SIE call per model")
    sub.add_parser("deploy", help="Deploy or reset the demo shop and save last-good snapshot")
    inv = sub.add_parser("investigate", help="Run live triage on an unhealthy deployment")
    inv.add_argument("--deployment", default=None)
    ver = sub.add_parser("verify", help="Verify rollout, pods ready, flat restarts, and SLO probe")
    ver.add_argument("deployment", nargs="?", default="orders")

    args = ap.parse_args()
    if args.cmd == "doctor":
        print(json.dumps(run_doctor(), indent=2, default=str))
    elif args.cmd == "deploy":
        deploy_shop()
        print(json.dumps({"deployed": True}))
    elif args.cmd == "investigate":
        d = investigate(Sie(), args.deployment)
        print(json.dumps(d.to_dict(), indent=2, default=str))
    elif args.cmd == "verify":
        print(json.dumps(verify(args.deployment), indent=2, default=str))


if __name__ == "__main__":
    main()
