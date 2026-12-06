"""Human approval. A proposal gets an id. Voice approval must be an explicit yes with no negation, given AFTER the
agent read the patch out loud. The token is bound to the exact patch, so the planner cannot approve one thing and
apply another. Pattern reused from the udhaar agent's approval queue."""
from __future__ import annotations

import hashlib, json, re, time, unicodedata, uuid
from pathlib import Path

from . import audit
from .config import RUNS

QUEUE = RUNS / "approvals.jsonl"

YES = re.compile(r"\b(haan|haa|han|ha+n ji|yes|yep|ok(ay)?|theek hai|thik hai|kar do|karo|apply|approve[d]?|go ahead|chalo|done|confirm(ed)?)\b", re.I)
NO = re.compile(r"\b(nahi|nahin|nai|mat|ruko|ruk|wait|no|cancel|stop|abhi nahi|hold|don'?t|band karo)\b", re.I)

# Sarvam and Whisper often write Hinglish in Devanagari. \b is unreliable next to Devanagari vowel signs, so these
# match whole space-separated words: no Devanagari letter or sign may touch either end.
_DEV = r"[\u0900-\u097F]"
_YES_DEV = ["हाँ", "हां", "हा", "हान", "हाँ जी", "हां जी", "ठीक है", "कर दो", "कर दीजिए", "करो", "अप्लाई",
            "चलो", "ओके", "यस", "कन्फर्म", "डन"]
_NO_DEV = ["नहीं", "नही", "नो", "मत", "रुको", "रुकिए", "रुक", "वेट", "कैंसल", "स्टॉप", "होल्ड", "बंद करो"]
YES_DEV = re.compile(rf"(?<!{_DEV})({'|'.join(map(re.escape, _YES_DEV))})(?!{_DEV})")
NO_DEV = re.compile(rf"(?<!{_DEV})({'|'.join(map(re.escape, _NO_DEV))})(?!{_DEV})")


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
    """'yes' | 'no' | 'unclear'. Negation wins in either script: 'haan... nahi ruko' and 'हाँ... नहीं रुको' are a no."""
    text = unicodedata.normalize("NFC", utterance)
    if NO.search(text) or NO_DEV.search(text):
        return "no"
    if YES.search(text) or YES_DEV.search(text):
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
