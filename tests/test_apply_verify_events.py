"""dry_run, apply, verify_progress and verify events, and incident_closed for recovered, declined and abstained
(Requirements 6.3, 9.1-9.3). kubectl and the SLO probe's port-forward and HTTP calls are faked: no cluster."""
from types import SimpleNamespace

import pytest

from oncall import approvals, audit, incident, kube, tools
from oncall import verify as verify_mod
from oncall.kube import Blocked, Patch

PATCH = Patch("set_env", "orders", {"name": "CACHE_WARM_MB", "value": "16"}, why="revert the change")
ALERT = {"deployment": "orders", "why": "orders unavailable for 31s", "since": 1_000_000.0}


def rows(action):
    return [r for r in audit.read() if r["action"] == action]


def token_for(patch):
    prop = approvals.propose(patch, "D1")
    return prop, approvals.approve_by_voice(prop, "haan apply kar do")["token"]


@pytest.fixture
def fake_kubectl(monkeypatch):
    """Records every kubectl call. A dry run returns `dry` (code, out); real commands succeed."""
    calls, state = [], {"dry": (0, "ok (server dry run)")}

    def fake(args, timeout=30, check=False, input_text=None):
        calls.append(args)
        return state["dry"] if "--dry-run=server" in args else (0, "deployment.apps/orders env updated")
    monkeypatch.setattr(kube, "kubectl", fake)
    return SimpleNamespace(calls=calls, state=state)


# ---- kube.apply_patch -------------------------------------------------------------------------
def test_dry_run_passed_then_apply_records_proposal_hash_and_ok(fake_kubectl):
    prop, tok = token_for(PATCH)
    res = kube.apply_patch(PATCH, tok)
    assert res["ok"] is True
    [dry] = rows("dry_run")
    assert dry["proposal"] == prop["id"] and dry["passed"] is True and "error" not in dry
    [app] = rows("apply")
    assert (app["proposal"], app["patch_hash"], app["ok"]) == (prop["id"], prop["patch_hash"], True)
    assert [r["action"] for r in audit.read()].index("dry_run") < [r["action"] for r in audit.read()].index("apply")
    assert ["--dry-run=server" in a for a in fake_kubectl.calls] == [True, False]


def test_dry_run_failure_is_recorded_and_nothing_is_applied(fake_kubectl):
    fake_kubectl.state["dry"] = (1, "Error from server (Invalid): bad env value")
    prop, tok = token_for(PATCH)
    with pytest.raises(Blocked, match="server dry run failed"):
        kube.apply_patch(PATCH, tok)
    [dry] = rows("dry_run")
    assert dry["proposal"] == prop["id"] and dry["passed"] is False and "bad env value" in dry["error"]
    assert rows("apply") == [] and all("--dry-run=server" in a for a in fake_kubectl.calls)


def test_rollout_only_patch_records_a_skipped_dry_run(fake_kubectl):
    p = Patch("rollout_restart", "orders")
    prop, tok = token_for(p)
    assert kube.apply_patch(p, tok)["ok"] is True
    [dry] = rows("dry_run")
    assert dry["passed"] is True and dry["skipped"] is True and dry["proposal"] == prop["id"]


def test_failed_command_makes_apply_not_ok(monkeypatch):
    monkeypatch.setattr(kube, "kubectl", lambda args, **kw: (0, "ok") if "--dry-run=server" in args else (1, "boom"))
    _, tok = token_for(PATCH)
    assert kube.apply_patch(PATCH, tok)["ok"] is False
    assert rows("apply")[0]["ok"] is False


# ---- verify.verify ----------------------------------------------------------------------------
class _Resp:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def fake_cluster(monkeypatch):
    pod = {"metadata": {"name": "orders-abc"}, "status": {"containerStatuses": [{"ready": True, "restartCount": 0}]}}
    monkeypatch.setattr(verify_mod, "kubectl", lambda args, **kw: (0, 'deployment "orders" successfully rolled out'))
    monkeypatch.setattr(verify_mod, "pods", lambda app=None: [pod])
    monkeypatch.setattr(verify_mod.time, "sleep", lambda s: None)
    monkeypatch.setattr(verify_mod.subprocess, "Popen", lambda *a, **kw: SimpleNamespace(terminate=lambda: None))
    monkeypatch.setattr(verify_mod.socket, "create_connection", lambda *a, **kw: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(verify_mod.urllib.request, "urlopen", lambda *a, **kw: _Resp())


def test_verify_writes_progress_for_every_check_and_the_proposal(fake_cluster):
    res = verify_mod.verify("orders", proposal="P1")
    assert res["healthy"] is True
    prog = [(r["check"], r["done"], r["of"]) for r in rows("verify_progress")]
    assert prog == [("rollout", 1, 1), ("pods_ready", 1, 1),
                    ("restarts", 5, 20), ("restarts", 10, 20), ("restarts", 15, 20), ("restarts", 20, 20),
                    ("slo", 5, 20), ("slo", 10, 20), ("slo", 15, 20), ("slo", 20, 20)]
    assert {r["proposal"] for r in rows("verify_progress")} == {"P1"}
    [v] = rows("verify")
    assert v["proposal"] == "P1" and v["healthy"] is True and v["checks"]["slo"] is True
    assert v["slo"]["success"] == 1.0 and "p95_ms" in v["slo"]
    assert rows("verify_progress")[-1]["t"] <= v["t"]


def test_failed_rollout_reports_zero_of_one(fake_cluster, monkeypatch):
    monkeypatch.setattr(verify_mod, "kubectl", lambda args, **kw: (1, "timed out waiting for the condition"))
    assert verify_mod.verify("orders")["healthy"] is False
    assert (rows("verify_progress")[0]["check"], rows("verify_progress")[0]["done"]) == ("rollout", 0)


def test_standalone_verify_tool_records_proposal_null(fake_cluster):
    tools.t_verify(tools.Session(sie=None), "orders")
    assert rows("verify")[0]["proposal"] is None
    assert "proposal" in rows("verify")[0]


# ---- incident_closed from the tools -----------------------------------------------------------
@pytest.fixture
def fake_apply(monkeypatch):
    state = {"healthy": True, "verify_calls": [], "applied": []}

    def fake_verify(dep, **kw):
        state["verify_calls"].append((dep, kw.get("proposal")))
        return {"healthy": state["healthy"], "checks": {}, "slo": {}, "problems": [] if state["healthy"] else ["x"]}
    monkeypatch.setattr(tools, "apply_patch", lambda patch, token: state["applied"].append(patch) or {"ok": True})
    monkeypatch.setattr(tools, "verify", fake_verify)
    return state


def session():
    s = tools.Session(sie=None)
    s.diagnosis = SimpleNamespace(patch=PATCH, failure_type="oomkilled")
    s.proposal = approvals.propose(PATCH, "D1")
    return s


def closes():
    return [(r.get("incident"), r["outcome"]) for r in rows("incident_closed")]


def test_healthy_verify_after_apply_closes_recovered_once(fake_apply):
    iid = incident.open_incident(ALERT)
    s = session()
    out = tools.t_apply_fix(s, s.proposal["id"], "haan apply kar do")
    assert out["applied"] is True and out["verified_healthy"] is True
    assert fake_apply["verify_calls"] == [("orders", s.proposal["id"])]
    assert closes() == [(iid, "recovered")] and rows("incident_closed")[0]["proposal"] == s.proposal["id"]
    assert incident.current() is None
    tools.t_apply_fix(s, s.proposal["id"], "haan")          # already applied: no second close
    assert len(closes()) == 1


def test_unhealthy_verify_leaves_the_incident_open(fake_apply):
    fake_apply["healthy"] = False
    iid = incident.open_incident(ALERT)
    s = session()
    assert tools.t_apply_fix(s, s.proposal["id"], "haan apply kar do")["verified_healthy"] is False
    assert closes() == [] and incident.current() == iid


def test_decline_closes_declined_once(fake_apply):
    iid = incident.open_incident(ALERT)
    s = session()
    tools.t_apply_fix(s, s.proposal["id"], "nahi, mat karo")
    tools.t_apply_fix(s, s.proposal["id"], "nahi")
    tools.t_apply_fix(s, s.proposal["id"], "haan apply kar do")
    assert closes() == [(iid, "declined")] and fake_apply["applied"] == []
    assert incident.current() is None


def _diagnosis(unsure, patch):
    return SimpleNamespace(id="D9", unsure=unsure, unsure_reason="top two failure types are too close" if unsure else None,
                           patch=patch, failure_type=None if unsure else "oomkilled", confidence=0.4, error_line=None,
                           facts={}, last_change={}, citations=[], spoken=lambda: "summary")


def test_unsure_diagnosis_without_proposal_closes_abstained(monkeypatch):
    monkeypatch.setattr(tools, "investigate", lambda sie, dep: _diagnosis(True, None))
    iid = incident.open_incident(ALERT)
    out = tools.t_investigate(tools.Session(sie=None))
    assert out["unsure"] is True and out["proposal_id"] is None
    assert closes() == [(iid, "abstained")] and rows("incident_closed")[0]["diagnosis"] == "D9"
    assert rows("proposal") == []


def test_sure_diagnosis_with_proposal_keeps_the_incident_open(monkeypatch):
    monkeypatch.setattr(tools, "investigate", lambda sie, dep: _diagnosis(False, PATCH))
    iid = incident.open_incident(ALERT)
    assert tools.t_investigate(tools.Session(sie=None))["proposal_id"]
    assert closes() == [] and incident.current() == iid
