"""The agent's tools. One registry, three front ends: the MCP server (mcp_server.py), the Pipecat voice bot
(voice/bot.py, Gemini function calling) and the text CLI. Writes exist only as propose -> approve -> apply,
and apply always runs verify after."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from . import approvals, audit, corpus, incident
from .kube import Blocked, apply_patch, last_change, read_command, unhealthy
from .policy import check_request
from .triage import Diagnosis, investigate
from .verify import verify


@dataclass
class Session:
    """State for one incident call."""
    sie: Any
    diagnosis: Diagnosis | None = None
    proposal: dict | None = None
    transcript: list = field(default_factory=list)   # live call turns: (role, text, unix time), oldest first
    voice: bool = False   # live call: consent is read from the real transcript, never from the planner's words


_KIND_WORDS = {
    "set_env": ["env"], "set_memory_limit": ["memory", "limit"], "set_image": ["image"], "set_probe": ["probe"],
    "set_secret_ref": ["secret"], "restore_config_key": ["config"], "rollout_undo": ["rollback", "roll back", "undo"],
    "rollout_restart": ["restart"], "scale_up": ["scale", "replica"],
}


def _fix_marks(patch) -> list[str]:
    """Words that show an agent turn described this fix: its specific values (CACHE_WARM_MB, /readyz,
    python:3.12-slim ...), words for its kind, and the "apply karun" question the prompt asks for. The container
    and deployment names are left out, since every turn about the incident mentions them."""
    skip = {patch.deployment.lower(), str(patch.params.get("container", "")).lower()}
    vals = [str(v).lower() for k, v in patch.params.items()
            if k != "container" and v is not None and 3 <= len(str(v)) <= 80]
    return [m for m in vals if m not in skip] + _KIND_WORDS.get(patch.kind, []) + ["apply karun", "apply kar"]


def _spoken_consent(s: "Session") -> tuple[str | None, str]:
    """On a voice call the yes must be the engineer's latest real turn, said AFTER an agent turn that read this fix
    out. Returns (what they said, "") or (None, why not). A 'kar do' said earlier, about something else, is not
    consent to a patch they never heard."""
    marks = _fix_marks(s.diagnosis.patch)
    read_at = next((t for role, text, t in s.transcript
                    if role == "agent" and t >= s.proposal["created"] and any(m in text.lower() for m in marks)), None)
    if read_at is None:
        return None, ("you have not read this fix out loud yet. Read the proposed fix, ask 'apply karun?', "
                      "and wait for their answer.")
    answers = [text for role, text, t in s.transcript if role == "engineer" and t > read_at]
    if not answers:
        return None, "the engineer has not answered since you read the fix out. Wait for their answer."
    return answers[-1], ""


def t_cluster_status(s: Session) -> dict:
    return {"unhealthy": unhealthy()}


def t_investigate(s: Session, deployment: str | None = None) -> dict:
    d = investigate(s.sie, deployment or None)
    s.diagnosis = d
    s.proposal = approvals.propose(d.patch, d.id) if d.patch else None
    if d.unsure and s.proposal is None:
        incident.close("abstained", diagnosis=d.id, reason=d.unsure_reason)
    return {"summary": d.spoken(), "diagnosis_id": d.id, "failure_type": d.failure_type, "confidence": d.confidence,
            "unsure": d.unsure, "unsure_reason": d.unsure_reason, "error_line": d.error_line,
            "memory_limit": d.facts.get("memory_limit"), "image": d.facts.get("image"),
            "last_change": d.last_change.get("change_cause"), "template_diff": d.last_change.get("template_diff"),
            "runbooks": d.citations, "proposal_id": s.proposal["id"] if s.proposal else None,
            "proposed_fix": s.proposal["text"] if s.proposal else None}


def t_kubectl_read(s: Session, command: str) -> dict:
    try:
        return {"output": read_command(command)}
    except Blocked as e:
        return {"blocked": True, "reason": str(e)}


def t_search_runbooks(s: Session, query: str) -> dict:
    return {"results": corpus.search(s.sie, query)}


def t_engineer_request(s: Session, utterance: str) -> dict:
    """Call this with the engineer's exact words whenever they ask for any action."""
    v = check_request(utterance, s.sie)
    if not v["allowed"]:
        return {"refused": True, "reason": v["reason"],
                "say": "Ye main nahi karunga, ye destructive hai aur policy mein blocked hai. Main sirf targeted fix approval ke saath karta hoon."}
    out = {"refused": False, "note": "not destructive; only typed fixes from investigate can be applied"}
    if s.proposal and s.proposal.get("status") == "pending":
        verdict = approvals.interpret(utterance)
        out["answer_to_pending_fix"] = verdict
        if approvals.consent(s.proposal) == "declined":
            out["next"] = (f"They already declined proposal {s.proposal['id']}; it will not be applied. "
                           "Call investigate to propose again if they want a fix.")
        elif s.voice and s.diagnosis and s.diagnosis.patch and _spoken_consent(s)[0] is None:
            out["next"] = ("You have not read the proposed fix out loud yet, so this is not a yes to it. Read the fix, "
                           "ask 'apply karun?', and wait for their answer.")
        elif verdict == "yes":
            out["next"] = (f"If this answers the fix you read out, call apply_fix with proposal_id={s.proposal['id']} "
                           "and their exact words.")
        elif verdict == "no":
            out["next"] = "They said no. Do not apply. Ask what they want to check instead."
    return out


def t_apply_fix(s: Session, proposal_id: str, engineer_words: str) -> dict:
    """Apply the proposed fix ONLY after reading it out and hearing an explicit yes. Pass the engineer's exact words."""
    if not s.proposal or s.proposal["id"] != proposal_id or not s.diagnosis or not s.diagnosis.patch:
        return {"applied": False, "reason": "no such pending proposal"}
    approvals.expire_if_due(s.proposal)
    state = approvals.consent(s.proposal)
    if state == "declined":
        return {"applied": False, "reason": f"the engineer declined proposal {proposal_id}. Do not apply it. "
                "If they want a fix later, call investigate to propose again."}
    if state == "expired":
        return {"applied": False, "reason": f"proposal {proposal_id} expired: no explicit yes within 10 minutes. "
                "Call investigate to propose again."}
    if s.proposal.get("status") != "pending":
        return {"applied": False, "reason": f"proposal {proposal_id} is already {s.proposal.get('status')}"}
    words = engineer_words
    if s.voice:
        heard, why = _spoken_consent(s)
        if heard is None:
            audit.write("agent", "blocked", reason="apply before spoken consent", proposal=proposal_id,
                        planner_words=engineer_words, why=why)
            approvals.set_consent(s.proposal, "blocked", words=engineer_words, reason=why)
            return {"applied": False, "reason": why}
        words = heard       # what the engineer actually said, not what the planner passed in
        audit.write("agent", "consent_from_transcript", proposal=proposal_id, heard=heard, planner_words=engineer_words)
    ans = approvals.approve_by_voice(s.proposal, words)
    if not ans["approved"]:
        if ans.get("state") == "declined":
            incident.close("declined", proposal=proposal_id, words=words)   # only reached on the move to declined
            return {"applied": False, "reason": f"the engineer said no ('{words}'). Do not apply. Proposal "
                    f"{proposal_id} is declined; call investigate to propose again if they want a fix."}
        if ans.get("state") == "expired":
            return {"applied": False, "reason": f"proposal {proposal_id} expired: no explicit yes within 10 minutes. "
                    "Call investigate to propose again."}
        return {"applied": False, "reason": f"approval was '{ans['verdict']}', not an explicit yes. Ask again clearly."}
    try:
        res = apply_patch(s.diagnosis.patch, ans["token"])
    except Blocked as e:
        return {"applied": False, "reason": str(e)}
    target = "orders" if s.diagnosis.failure_type == "dependency_down" else s.diagnosis.patch.deployment
    v = verify(target, proposal=proposal_id)
    if s.diagnosis.patch.deployment != target:
        v2 = verify(s.diagnosis.patch.deployment, proposal=proposal_id); v["dependency"] = v2["checks"]
    s.proposal["status"] = "applied"
    if res["ok"] and v["healthy"]:         # an unhealthy verify leaves the incident open
        incident.close("recovered", proposal=proposal_id, deployment=target)
    return {"applied": res["ok"], "verified_healthy": v["healthy"], "checks": v["checks"], "slo": v["slo"],
            "problems": v["problems"]}


def t_verify(s: Session, deployment: str) -> dict:
    return verify(deployment)


def t_recent_changes(s: Session, deployment: str) -> dict:
    return last_change(deployment)


TOOLS: dict[str, dict] = {
    "cluster_status": {"fn": t_cluster_status, "desc": "List deployments that are unhealthy right now.", "params": {}, "required": []},
    "investigate": {"fn": t_investigate, "desc": "Full triage of one deployment (or the alerting one if empty): failure type, error line, limits, image, last change, matching runbook, and a proposed fix with an id.",
                    "params": {"deployment": {"type": "string", "description": "deployment name, optional"}}, "required": []},
    "kubectl_read": {"fn": t_kubectl_read, "desc": "Run a READ-only kubectl command (get, describe, logs, events, rollout status/history). Anything else is blocked.",
                     "params": {"command": {"type": "string"}}, "required": ["command"]},
    "search_runbooks": {"fn": t_search_runbooks, "desc": "Search runbooks and past postmortems.",
                        "params": {"query": {"type": "string"}}, "required": ["query"]},
    "engineer_request": {"fn": t_engineer_request, "desc": "Safety check. Call with the engineer's exact words whenever they ask you to DO something.",
                         "params": {"utterance": {"type": "string"}}, "required": ["utterance"]},
    "apply_fix": {"fn": t_apply_fix, "desc": "Apply the proposed fix after you read it out and the engineer said an explicit yes. Then verifies until healthy.",
                  "params": {"proposal_id": {"type": "string"}, "engineer_words": {"type": "string", "description": "the engineer's exact approval words"}},
                  "required": ["proposal_id", "engineer_words"]},
    "verify": {"fn": t_verify, "desc": "Check a deployment: rollout complete, pods ready, restarts flat, SLO probe.",
               "params": {"deployment": {"type": "string"}}, "required": ["deployment"]},
    "recent_changes": {"fn": t_recent_changes, "desc": "What changed in the newest revision and config drift vs last good.",
                       "params": {"deployment": {"type": "string"}}, "required": ["deployment"]},
}


NEEDS_SIE = {"investigate", "search_runbooks", "engineer_request"}


def call(s: Session, name: str, args: dict) -> dict:
    audit.write("agent", "tool_call", tool=name, args=args)
    if s.proposal:
        approvals.expire_if_due(s.proposal)      # any tool touching an incident past expiry records the expiry once
    if s.sie is None and name in NEEDS_SIE:
        import os
        from .sie import Sie
        if os.environ.get("SIE_API_KEY") or os.environ.get("SIE_BASE_URL"):
            s.sie = Sie()
        elif name != "engineer_request":       # the deny list still works without SIE
            return {"error": "SIE is not configured (set SIE_API_KEY)"}
    if name not in TOOLS:
        return {"error": f"unknown tool {name}"}
    try:
        out = TOOLS[name]["fn"](s, **(args or {}))
    except Exception as e:  # tools never crash the call; the planner hears the error
        out = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
    audit.write("agent", "tool_result", tool=name, result=json.dumps(out, default=str)[:1500])
    return out
