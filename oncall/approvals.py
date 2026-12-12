"""Human approval. A proposal gets an id. Voice approval must be an explicit yes with no negation, given AFTER the
agent read the patch out loud. The token is bound to the exact patch, so the planner cannot approve one thing and
apply another. Pattern reused from the udhaar agent's approval queue."""
from __future__ import annotations

import hashlib, json, re, time, unicodedata, uuid
from pathlib import Path

from . import audit
from .config import RUNS

QUEUE = RUNS / "approvals.jsonl"
TTL_S = 600          # a proposal and its approval token both lapse after 10 minutes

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
    created = time.time()
    rec = {"id": "P" + uuid.uuid4().hex[:5].upper(), "patch_hash": _h(patch), "patch": json.loads(patch.key()),
           "text": patch.describe(), "why": patch.why, "diagnosis": diagnosis_id, "status": "pending",
           "created": created, "expires": created + TTL_S}
    with QUEUE.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    # Was "proposed" before the console API; readers accept both names for old logs.
    audit.write("agent", "proposal", proposal=rec["id"], kind=patch.kind, text=rec["text"], why=patch.why,
                patch_hash=rec["patch_hash"], created=created, expires=rec["expires"])
    audit.write("agent", "consent_changed", proposal=rec["id"], state="awaiting")
    return rec


def interpret(utterance: str) -> str:
    """'yes' | 'no' | 'unclear'. Negation wins in either script: 'haan... nahi ruko' and 'हाँ... नहीं रुको' are a no."""
    text = unicodedata.normalize("NFC", utterance)
    if NO.search(text) or NO_DEV.search(text):
        return "no"
    if YES.search(text) or YES_DEV.search(text):
        return "yes"
    return "unclear"


FINAL = ("declined", "expired")           # no answer moves a proposal out of these; the agent must propose again
EXPIRABLE = ("awaiting", "unclear", "blocked")


def consent(proposal: dict) -> str:
    """The proposal's Consent_State. Proposals made before consent tracking count as awaiting."""
    return proposal.get("consent", "awaiting")


def set_consent(proposal: dict, state: str, words: str | None = None, reason: str | None = None) -> None:
    proposal["consent"] = state
    extra = {k: v for k, v in (("words", words), ("reason", reason)) if v is not None}
    audit.write("agent", "consent_changed", proposal=proposal["id"], state=state, **extra)


def expire_if_due(proposal: dict, now: float | None = None) -> bool:
    """Mark a proposal expired once its expiry has passed without a yes. Writes consent_changed only on the
    transition, so it is safe to call on every tool call. Blocked counts as still waiting: a refused early apply
    must not keep a stale fix alive past its 10 minutes."""
    exp = proposal.get("expires")
    if exp is None or proposal.get("status") != "pending" or consent(proposal) not in EXPIRABLE:
        return False
    if (time.time() if now is None else now) <= exp:
        return False
    proposal["status"] = "expired"
    set_consent(proposal, "expired", reason="no explicit yes within 10 minutes")
    return True


def approve_by_voice(proposal: dict, utterance: str, who: str = "on-call") -> dict:
    expire_if_due(proposal)
    v = interpret(utterance)
    audit.write(who, "approval_answer", proposal=proposal["id"], utterance=utterance, verdict=v)
    if consent(proposal) in FINAL:            # a declined or expired proposal stays that way, even after a yes
        return {"approved": False, "verdict": v, "state": consent(proposal)}
    state = {"yes": "approved", "no": "declined"}.get(v, "unclear")
    set_consent(proposal, state, words=utterance)
    if v != "yes":
        return {"approved": False, "verdict": v, "state": state}
    token = {"id": proposal["id"], "patch_hash": proposal["patch_hash"], "who": who, "utterance": utterance,
             "at": time.time()}
    return {"approved": True, "verdict": v, "state": state, "token": token}


def check_token(token: dict, patch) -> None:
    from .kube import Blocked as KBlocked
    if not token or token.get("patch_hash") != _h(patch):
        audit.write("agent", "blocked", reason="apply without a matching approval", patch=patch.key())
        raise KBlocked("no approval for this exact patch")
    if time.time() - token.get("at", 0) > TTL_S:
        raise KBlocked("approval older than 10 minutes, ask again")
