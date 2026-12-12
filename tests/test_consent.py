"""On a live call, consent must be the engineer's own words, said after the agent read the fix out.
These replay the 6 Dec 2026 call where a "kar do" said before the fix was read out got the patch applied."""
from types import SimpleNamespace

import pytest

from oncall import approvals, tools
from oncall.kube import Patch

T = 1_000_000.0      # proposal created at T
PATCH = Patch("set_env", "orders", {"name": "CACHE_WARM_MB", "value": "16"}, why="revert the change")


@pytest.fixture
def applied(monkeypatch):
    calls = []
    monkeypatch.setattr(tools, "apply_patch", lambda patch, token: calls.append((patch, token)) or {"ok": True})
    monkeypatch.setattr(tools, "verify", lambda dep, **kw: {"healthy": True, "checks": {}, "slo": {}, "problems": []})
    return calls


def session(*turns, voice=True):
    s = tools.Session(sie=None, voice=voice)
    s.diagnosis = SimpleNamespace(patch=PATCH, failure_type="oomkilled")
    s.proposal = {"id": "P1", "patch_hash": approvals._h(PATCH), "status": "pending", "created": T}
    s.transcript = list(turns)
    return s


READ_OUT = ("agent", "Fix: CACHE_WARM_MB ko wapas 16 kar deta hoon. Apply karun?", T + 5)


def test_kar_do_before_read_out_is_not_consent(applied):
    # the real call: "kar do" came while investigate was still running, the fix was never read out
    s = session(("agent", "Alert aaya hai, chalo investigate karte hain.", T - 4), ("engineer", "कर दो", T - 2))
    out = tools.t_apply_fix(s, "P1", "कर दो")
    assert out["applied"] is False and "not read this fix out" in out["reason"]
    assert applied == []


def test_yes_after_read_out_applies(applied):
    s = session(READ_OUT, ("engineer", "haan apply kar do", T + 9))
    out = tools.t_apply_fix(s, "P1", "haan apply kar do")
    assert out["applied"] is True and len(applied) == 1
    assert applied[0][1]["utterance"] == "haan apply kar do"
    assert s.proposal["status"] == "applied"
    assert tools.t_apply_fix(s, "P1", "haan")["applied"] is False      # one approval, one apply


def test_devanagari_yes_after_read_out_applies(applied):
    s = session(READ_OUT, ("engineer", "हाँ अप्लाई कर दो", T + 9))
    assert tools.t_apply_fix(s, "P1", "haan apply kar do")["applied"] is True


def test_planner_cannot_put_words_in_their_mouth(applied):
    # the engineer said "ruko"; the planner claims "haan apply kar do"
    s = session(READ_OUT, ("engineer", "ruko, pehle logs dikhao", T + 9))
    out = tools.t_apply_fix(s, "P1", "haan apply kar do")
    assert out["applied"] is False and applied == []


def test_latest_answer_wins(applied):
    s = session(READ_OUT, ("engineer", "haan", T + 8), ("engineer", "nahi ruko", T + 10))
    assert tools.t_apply_fix(s, "P1", "haan")["applied"] is False


def test_no_answer_yet(applied):
    s = session(READ_OUT)
    out = tools.t_apply_fix(s, "P1", "haan apply kar do")
    assert out["applied"] is False and "not answered" in out["reason"]


def test_turn_that_does_not_describe_the_fix_is_not_a_read_out(applied):
    s = session(("agent", "Ek second, orders ke logs dekh raha hoon.", T + 3), ("engineer", "haan theek hai", T + 6))
    assert tools.t_apply_fix(s, "P1", "haan theek hai")["applied"] is False


def test_engineer_request_does_not_call_an_early_kar_do_a_yes():
    s = session(("engineer", "कर दो", T + 1))
    out = tools.t_engineer_request(s, "कर दो")
    assert "not read the proposed fix" in out["next"]


def test_text_front_ends_still_use_typed_words(applied):
    # MCP / CLI: no transcript, the human types the approval
    s = session(voice=False)
    assert tools.t_apply_fix(s, "P1", "haan apply kar do")["applied"] is True


def test_fix_marks_skip_names_every_turn_mentions():
    p = Patch("set_image", "orders", {"container": "orders", "image": "python:3.12-slim"})
    marks = tools._fix_marks(p)
    assert "python:3.12-slim" in marks and "image" in marks and "orders" not in marks
