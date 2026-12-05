from __future__ import annotations
import os
from functools import lru_cache
from pathlib import Path
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"

_TOOLS_BIN = Path(r"D:\tools\bin")
if _TOOLS_BIN.is_dir() and str(_TOOLS_BIN) not in os.environ.get("PATH", ""):
    os.environ["PATH"] = str(_TOOLS_BIN) + os.pathsep + os.environ.get("PATH", "")

_LOCAL_KUBE = ROOT / ".kube" / "config"
if _LOCAL_KUBE.is_file() and not os.environ.get("KUBECONFIG"):
    os.environ["KUBECONFIG"] = str(_LOCAL_KUBE)

load_dotenv(ROOT / ".env", override=False)


@lru_cache
def policy() -> dict:
    return yaml.safe_load((ROOT / "policy.yaml").read_text(encoding="utf-8"))


def ns() -> str:
    return os.environ.get("ONCALL_NAMESPACE") or policy()["cluster"]["namespace"]
