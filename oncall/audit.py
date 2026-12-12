"""Append-only audit log. Every tool call, block, approval, apply and verify lands here."""
from __future__ import annotations
import json, time, uuid
from pathlib import Path
from .config import RUNS
from . import incident

LOG = RUNS / "audit.jsonl"


def write(actor: str, action: str, **fields) -> dict:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "t": round(time.time(), 3), "id": uuid.uuid4().hex[:8],
           "actor": actor, "action": action, **fields}
    if "incident" not in rec and (iid := incident.current()):
        rec["incident"] = iid
    with LOG.open("a", encoding="utf-8") as f:   # utf-8 always: Windows' default cp1252 can't hold Devanagari
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    return rec


def read(since: float = 0.0) -> list[dict]:
    if not LOG.exists():
        return []
    lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    return [r for r in (json.loads(l) for l in lines if l.strip()) if r["t"] >= since]
