"""consent_changed events for approved, declined, unclear, blocked and expired, and no apply for a declined or
expired proposal (Requirements 7.2-7.5)."""
import time
from types import SimpleNamespace

import pytest

from oncall import approvals, audit, tools
from oncall.kube import Patch

PATCH = Patch("set_env", "orders", {"name": "CACHE_WARM_MB", "value": "16"}, why="revert the change")


@pytest.fixture
def applied(monkeypatch):
    calls = []
    monkeypatch.setattr(tools, "apply_patch", lambda patch, token: calls.append((patch, token)) or {"ok": True})
    monkeypatch.setattr(tools, "verify", lambda dep, **kw: {"healthy": True, "checks": {}, "slo": {}, "problems": []})
    return calls


def session(*turns, voice=False, age=0.0):
    """A session holding a real proposal from approvals.propose, created `age` seconds ago."""
    s = tools.Session(sie=None, voice=voice)
    s.diagnosis = SimpleNamespace(patch=PATCH, failure_type="oomkilled")
    s.proposal = approvals.propose(PATCH, "D1")
    s.proposal["created"] -= age
    s.proposal["expires"] -= age
    c = s.proposal["created"]
    s.transcript = [(role, text, c + dt) for role, text, dt in turns]
    return s


def consent_rows():
    return [{k: r.get(k) for k in ("proposal", "state", "words", "reason")}
            for r in audit.read() if r["action"] == "consent_changed"]


READ_OUT = ("agent", "Fix: CACHE_WARM_MB ko wapas 16 kar deta hoon. Apply karun?", 5)


@pytest.mark.parametrize("words,state", [("haan apply kar do", "approved"), ("nahi ruko", "declined"),
                                         ("hmm ek minute logs dikhao", "unclear")])
def test_answer_writes_consent_changed_with_words(words, state):
    s = session()
    approvals.approve_by_voice(s.proposal, words)
    assert consent_rows()[-1] == {"proposal": s.proposal["id"], "state": state, "words": words, "reason": None}
    assert s.proposal["consent"] == state
    assert [r["verdict"] for r in audit.read() if r["action"] == "approval_answer"]   # still written


def test_declined_stays_declined(applied):
    s = session()
    assert tools.t_apply_fix(s, s.proposal["id"], "nahi, mat karo")["applied"] is False
    out = tools.t_apply_fix(s, s.proposal["id"], "haan apply kar do")
    assert out["applied"] is False and "declined" in out["reason"] and applied == []
    assert [r["state"] for r in consent_rows()] == ["awaiting", "declined"]
    assert "declined" in tools.t_engineer_request(s, "haan kar do")["next"]


def test_unclear_then_yes_applies(applied):
    s = session()
    assert tools.t_apply_fix(s, s.proposal["id"], "hmm")["applied"] is False
    assert tools.t_apply_fix(s, s.proposal["id"], "haan apply kar do")["applied"] is True
    assert [r["state"] for r in consent_rows()] == ["awaiting", "unclear", "approved"] and len(applied) == 1


@pytest.mark.parametrize("turns,why", [((), "not read this fix out"), ((READ_OUT,), "not answered")])
def test_voice_apply_before_read_out_or_answer_is_blocked(applied, turns, why):
    s = session(*turns, voice=True)
    out = tools.t_apply_fix(s, s.proposal["id"], "कर दो")
    assert out["applied"] is False and applied == []
    row = consent_rows()[-1]
    assert row["state"] == "blocked" and why in row["reason"] and row["words"] == "कर दो"
    assert [r for r in audit.read() if r["action"] == "blocked"]          # the existing blocked row stays


def test_blocked_then_yes_after_read_out_applies(applied):
    s = session(voice=True)
    tools.t_apply_fix(s, s.proposal["id"], "कर दो")
    s.transcript += [(r, t, s.proposal["created"] + dt) for r, t, dt in (READ_OUT, ("engineer", "haan", 9))]
    assert tools.t_apply_fix(s, s.proposal["id"], "haan")["applied"] is True
    assert [r["state"] for r in consent_rows()] == ["awaiting", "blocked", "approved"]


@pytest.mark.parametrize("first", ["awaiting", "unclear", "blocked"])
def test_expired_proposal_is_refused_and_expiry_written_once(applied, first):
    s = session(READ_OUT, ("engineer", "haan apply kar do", 9), age=601)
    s.proposal["consent"] = first          # the state it was in when the 10 minutes ran out
    for _ in range(2):
        out = tools.t_apply_fix(s, s.proposal["id"], "haan apply kar do")
        assert out["applied"] is False and "expired" in out["reason"]
    assert applied == []
    assert [r["state"] for r in consent_rows()].count("expired") == 1
    assert s.proposal["status"] == "expired" and s.proposal["consent"] == "expired"


def test_any_tool_call_records_expiry(applied):
    s = session(age=601)
    tools.call(s, "verify", {"deployment": "orders"})
    tools.call(s, "verify", {"deployment": "orders"})
    assert [r["state"] for r in consent_rows()] == ["awaiting", "expired"]
    assert s.proposal["status"] == "expired"


def test_not_expired_before_600s_and_approved_never_expires(applied):
    s = session(age=590)
    assert approvals.expire_if_due(s.proposal) is False
    assert tools.t_apply_fix(s, s.proposal["id"], "haan apply kar do")["applied"] is True
    assert approvals.expire_if_due(s.proposal, now=time.time() + 3600) is False
    assert s.proposal["status"] == "applied" and s.proposal["consent"] == "approved"
