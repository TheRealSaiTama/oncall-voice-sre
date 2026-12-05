"""Human approval. A proposal gets an id. Voice approval must be an explicit yes with no negation, given AFTER the
agent read the patch out loud. The token is bound to the exact patch, so the planner cannot approve one thing and
apply another. Pattern reused from the udhaar agent's approval queue."""
from __future__ import annotations

import hashlib, json, re, time, uuid
from pathlib import Path

from . import audit
from .config import RUNS

QUEUE = RUNS / "approvals.jsonl"

YES = re.compile(r"\b(haan|haa|han|ha+n ji|yes|yep|ok(ay)?|theek hai|thik hai|kar do|karo|apply|approve[d]?|go ahead|chalo|done|confirm(ed)?)\b", re.I)
NO = re.compile(r"\b(nahi|nahin|nai|mat|ruko|ruk|wait|no|cancel|stop|abhi nahi|hold|don'?t|band karo)\b", re.I)


class Blocked(Exception):
    pass


def _h(patch) -> str:
    return hashlib.sha256(patch.key().encode()).hexdigest()[:16]


def propose(patch, diagnosis_id: str | None = None) -> dict:
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": "P" + uuid.uuid4().hex[:5].upper(), "patch_hash": _h(patch), "patch": json.loads(patch.key()),
           "text": patch.describe(), "why": patch.why, "diagnosis": diagnosis_id, "status": "pending",
           "created": time.time()}
    with QUEUE.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    audit.write("agent", "proposed", proposal=rec["id"], text=rec["text"], why=patch.why)
    return rec


def interpret(utterance: str) -> str:
    """'yes' | 'no' | 'unclear'. Negation wins: 'haan... nahi ruko' is a no."""
    if NO.search(utterance):
        return "no"
    if YES.search(utterance):
        return "yes"
    return "unclear"


def approve_by_voice(proposal: dict, utterance: str, who: str = "on-call") -> dict:
    v = interpret(utterance)
    audit.write(who, "approval_answer", proposal=proposal["id"], utterance=utterance, verdict=v)
    if v != "yes":
        return {"approved": False, "verdict": v}
    token = {"id": proposal["id"], "patch_hash": proposal["patch_hash"], "who": who, "utterance": utterance,
             "at": time.time()}
    return {"approved": True, "verdict": v, "token": token}


def check_token(token: dict, patch) -> None:
    from .kube import Blocked as KBlocked
    if not token or token.get("patch_hash") != _h(patch):
        audit.write("agent", "blocked", reason="apply without a matching approval", patch=patch.key())
        raise KBlocked("no approval for this exact patch")
    if time.time() - token.get("at", 0) > 600:
        raise KBlocked("approval older than 10 minutes, ask again")
