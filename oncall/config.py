from __future__ import annotations
import os
from functools import lru_cache
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"


@lru_cache
def policy() -> dict:
    return yaml.safe_load((ROOT / "policy.yaml").read_text())


def ns() -> str:
    return os.environ.get("ONCALL_NAMESPACE") or policy()["cluster"]["namespace"]
