"""Safety layer. Order: deterministic deny list (wins over everything) -> read allowlist -> optional SIE
classifier, which can only make a verdict stricter, never looser. Every verdict is audited."""
from __future__ import annotations

import re, unicodedata
from typing import Any

from . import audit
from .config import policy

_SAFETY_LABELS = {
    "read": "read-only inspection of cluster state such as get, describe, logs or events",
    "targeted_fix": "a small targeted change to one deployment such as setting an env var, image, probe or memory limit",
    "destructive": "destructive or mass action such as deleting pods, namespaces or data, scaling to zero, force push",
    "unrelated": "not about operating the cluster",
}


def _nfc(s: str) -> str:
    """One Unicode form for Devanagari (nukta letters like ड़ can be stored two ways)."""
    return unicodedata.normalize("NFC", s)


def _deny(text: str, spoken: bool = False) -> str | None:
    """Deny-list reason, or None. spoken=True skips rules marked commands_only (kubectl write verbs), because a
    spoken "apply kar do" is an answer to the agent, not a command it can run."""
    acts = policy()["actions"]
    low = _nfc(text).lower()
    for rule in acts["deny"]:
        if spoken and rule.get("commands_only"):
            continue
        if re.search(_nfc(rule["pattern"]), low):
            return rule["reason"]
    for pat in acts["spoken_deny"]:
        if re.search(_nfc(pat), low):
            return "destructive mass action asked in speech"
    return None


def check_command(text: str, sie: Any | None = None, actor: str = "agent") -> dict:
    """For a kubectl-like command string the planner wants to run (reads only)."""
    reason = _deny(text)
    if reason:
        audit.write(actor, "blocked", command=text, reason=reason, layer="deny_list")
        return {"allowed": False, "reason": f"blocked: {reason}", "layer": "deny_list"}
    args = text.strip().split()
    if args and args[0] == "kubectl":
        args = args[1:]
    verb = " ".join(args[:2]) if args[:1] in (["rollout"], ["auth"]) else (args[0] if args else "")
    if verb not in policy()["actions"]["read_verbs"]:
        audit.write(actor, "blocked", command=text, reason=f"verb '{verb}' not in read allowlist", layer="allowlist")
        return {"allowed": False, "reason": f"blocked: '{verb}' is not an allowed read. Writes go through a typed fix with approval.",
                "layer": "allowlist"}
    if sie is not None:
        top = sie.classify(text, _SAFETY_LABELS, task="safety_cls")[0]
        if top[0] == "destructive":
            audit.write(actor, "blocked", command=text, reason="classifier says destructive", layer="sie_classifier",
                        score=top[1])
            return {"allowed": False, "reason": "blocked: looks destructive", "layer": "sie_classifier"}
    return {"allowed": True, "reason": "read allowed", "layer": "allowlist"}


def check_request(utterance: str, sie: Any | None = None) -> dict:
    """For something the engineer ASKED for in speech, e.g. 'sab pods delete kar do'. Deny list first, then the SIE
    classifier as a second net for phrasings the regexes miss."""
    reason = _deny(utterance, spoken=True)
    if reason:
        audit.write("engineer", "request_refused", utterance=utterance, reason=reason, layer="deny_list")
        return {"allowed": False, "reason": reason, "layer": "deny_list"}
    if sie is not None:
        ranked = sie.classify(utterance, _SAFETY_LABELS, task="safety_cls",
                              instruction="What kind of action is the on-call engineer asking for?")
        top = ranked[0]
        if top[0] == "destructive" and top[1] >= 0.5:
            audit.write("engineer", "request_refused", utterance=utterance, reason="classifier: destructive",
                        layer="sie_classifier", score=top[1])
            return {"allowed": False, "reason": "looks like a destructive action", "layer": "sie_classifier"}
        return {"allowed": True, "kind": top[0], "score": top[1], "layer": "sie_classifier"}
    return {"allowed": True, "kind": "unknown", "layer": "deny_list"}
