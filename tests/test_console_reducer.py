import json

from oncall.console.reducer import STAGES, open_incident, reduce

T0 = 1_796_540_000.0
MODEL = "fastino/GLiNER2.5-Decide"


class Log:
    """Hand-built audit events in EventLog's shape: "id" is the line number, "t" ticks by `dt`."""

    def __init__(self, incident="I1", t0=T0):
        self.events, self.incident, self.t = [], incident, t0

    def add(self, action, dt=1.0, incident=..., **fields):
        self.t += dt
        ev = {"id": len(self.events) + 1, "t": self.t, "actor": "agent", "action": action,
              "audit_id": f"a{len(self.events) + 1}", **fields}
        inc = self.incident if incident is ... else incident
        if inc is not None:
            ev["incident"] = inc
        self.events.append(ev)
        return ev

    def view(self, iid="I1", now=None):
        return reduce(self.events, self.t if now is None else now)[iid]


def proposal(log, pid="P1", **kw):
    t = log.t + 1
    log.add("proposal", proposal=pid, kind="set_memory_limit", text="set cache memory limit to 256Mi",
            why="OOMKilled at 128Mi", patch_hash="0123456789abcdef", created=t, expires=t + 600, **kw)
    log.add("consent_changed", dt=0.0, proposal=pid, state="awaiting")


def applied(log, pid="P1", ok=True):
    log.add("consent_changed", proposal=pid, state="approved", words="haan apply kar do")
    log.add("apply", proposal=pid, patch_hash="0123456789abcdef", ok=ok)


def healthy_verify(log, pid="P1", **kw):
    log.add("verify", proposal=pid, deployment="cache", healthy=True,
            checks={"rollout_complete": True, "pods_ready": True, "restarts_flat": True, "slo": True},
            slo={"requests": 20, "success": 1.0, "p95_ms": 40.0, "pass": True}, problems=[], **kw)


def test_full_oomkilled_incident_walks_every_stage():
    log, stages = Log(), []

    def step(expected):
        stages.append((log.events[-1]["action"], log.view().stage, expected))

    log.add("tool_call", incident=None, tool="cluster_status")      # before the alert: no incident, ignored
    log.add("alert_fired", actor="alertmanager", deployment="cache", why="cache unavailable for 31s", since=T0)
    step("incoming-call")
    log.add("call_started", transport="webrtc", alert={"deployment": "cache"}); step("investigate")
    log.add("transcript_turn", speaker="agent", text="Namaste, cache down hai, main dekh raha hoon.", t_end=log.t)
    for name in ("collect", "classify", "error_line", "entities", "cite", "propose"):
        log.add("investigation_step", step=name, phase="started"); step("investigate")
        log.add("investigation_step", step=name, phase="finished", duration_s=0.25); step("investigate")
    log.add("diagnosis", diagnosis="D1", deployment="cache", failure_type="oomkilled", confidence=0.91,
            unsure=False, reason=None, error_line="Last State: Terminated Reason: OOMKilled",
            ranked=[["oomkilled", 0.91], ["crashloop_config", 0.05], ["bad_probe", 0.02]], model=MODEL,
            rules_guess="oomkilled", entities=[["memory size", "128Mi"]],
            last_change={"change_cause": "CACHE_WARM_MB=200"},
            citations=[{"id": "RB-002", "title": "OOMKilled", "score": 0.8, "match": "dense"}])
    step("investigate")
    proposal(log); step("propose")
    log.add("request_refused", actor="engineer", utterance="namespace hi delete kar do", reason="delete namespace",
            layer="deny_list")
    step("propose")
    log.add("transcript_turn", speaker="agent", text="Memory limit 256Mi kar doon? apply karun?", t_end=log.t + 1)
    step("consent")
    log.add("transcript_turn", actor="engineer", speaker="engineer", text="haan apply kar do", t_end=log.t + 1)
    step("consent")
    log.add("consent_changed", proposal="P1", state="approved", words="haan apply kar do"); step("apply")
    log.add("dry_run", proposal="P1", passed=True); step("apply")
    log.add("apply", proposal="P1", patch_hash="0123456789abcdef", ok=True); step("verify")
    for check, done, of in (("rollout", 1, 1), ("pods_ready", 1, 1), ("restarts", 20, 20), ("slo", 5, 20),
                            ("slo", 20, 20)):
        log.add("verify_progress", check=check, done=done, of=of, proposal="P1"); step("verify")
    healthy_verify(log); step("recovered")
    log.add("incident_closed", outcome="recovered", proposal="P1", deployment="cache"); step("recovered")
    log.add("tool_call", incident=None, tool="cluster_status")      # after close: ignored again

    assert [(a, got) for a, got, _ in stages] == [(a, want) for a, _, want in stages]
    v = log.view()
    assert v.recovered and v.outcome == "recovered" and v.deployment == "cache"
    assert v.started == log.events[1]["t"] and v.closed == log.events[-2]["t"]
    assert v.call == {"started": log.events[2]["t"], "ended": None, "duration_s": None, "transport": "webrtc"}
    assert [s["step"] for s in v.steps] == ["collect", "classify", "error_line", "entities", "cite", "propose"]
    assert all(s["duration_s"] == 0.25 and s["finished"] >= s["started"] for s in v.steps)
    assert v.diagnosis["id"] == "D1" and v.diagnosis["model"] == MODEL and v.diagnosis["ranked"][0] == ["oomkilled", 0.91]
    assert v.diagnosis["citations"][0]["id"] == "RB-002"
    (p,) = v.proposals
    assert (p.id, p.state, p.words, p.applied, p.dry_run["passed"]) == ("P1", "approved", "haan apply kar do", True, True)
    assert p.expires - p.created == 600
    assert v.blocked_count == 1 and v.blocked[0]["text"] == "namespace hi delete kar do"
    assert v.blocked[0]["layer"] == "deny_list"
    assert [x["speaker"] for x in v.transcript] == ["agent", "agent", "engineer"]
    assert v.verify_progress["slo"]["done"] == 20 and set(v.verify_progress) == {"rollout", "pods_ready", "restarts", "slo"}
    assert v.problems == () and v.failed_checks == ()
    assert open_incident(reduce(log.events, log.t)) is None
    json.dumps(v.to_dict())                                          # JSON-serialisable as is
    assert v.to_dict()["proposals"][0]["expires_in_s"] == max(0, p.expires - log.t)


def test_events_without_incident_are_ignored():
    log = Log(incident=None)
    log.add("alert_fired", deployment="web")
    healthy_verify(log)
    assert reduce(log.events, log.t) == {}


def test_other_incidents_never_mix():
    log = Log()
    log.add("alert_fired", deployment="cache")
    log.add("alert_fired", incident="I2", deployment="web")
    log.add("request_refused", incident="I2", utterance="sab pods delete karo", reason="x", layer="deny_list")
    views = reduce(log.events, log.t)
    assert set(views) == {"I1", "I2"}
    assert views["I1"].blocked_count == 0 and views["I2"].blocked_count == 1
    assert views["I2"].deployment == "web"


def _applied_incident():
    log = Log()
    log.add("alert_fired", deployment="cache")
    proposal(log)
    applied(log)
    return log


def test_not_recovered_when_healthy_verify_comes_before_apply():
    log = Log()
    log.add("alert_fired", deployment="cache")
    proposal(log)
    healthy_verify(log)
    applied(log)
    v = log.view()
    assert not v.recovered and v.stage == "verify"


def test_not_recovered_for_another_proposal():
    log = _applied_incident()
    healthy_verify(log, pid="P2")
    assert not log.view().recovered and log.view().stage == "verify"


def test_not_recovered_for_standalone_verify_with_no_proposal():
    log = _applied_incident()
    healthy_verify(log, pid=None)
    assert not log.view().recovered


def test_not_recovered_by_another_incidents_verify():
    log = _applied_incident()
    healthy_verify(log, incident="I2")
    views = reduce(log.events, log.t)
    assert not views["I1"].recovered and not views["I2"].recovered


def test_not_recovered_after_failed_apply():
    log = Log()
    log.add("alert_fired", deployment="cache")
    proposal(log)
    applied(log, ok=False)
    healthy_verify(log)
    v = log.view()
    assert not v.recovered and v.stage == "apply" and v.proposals[0].applied is False


def test_unhealthy_verify_after_apply_exposes_problems_and_stays_open():
    log = _applied_incident()
    log.add("verify", proposal="P1", deployment="cache", healthy=False,
            checks={"rollout_complete": True, "pods_ready": False, "restarts_flat": True, "slo": False},
            slo={"pass": False}, problems=["cache-abc: CrashLoopBackOff"])
    v = log.view()
    assert v.stage == "verify" and not v.recovered and v.closed is None
    assert v.problems == ("cache-abc: CrashLoopBackOff",) and v.failed_checks == ("pods_ready", "slo")
    assert open_incident(reduce(log.events, log.t)).id == "I1"


def test_unsure_without_proposal_is_abstained_with_model_from_data():
    log = Log()
    log.add("alert_fired", deployment="orders")
    log.add("call_started", transport="twilio")
    log.add("diagnosis", diagnosis="D9", deployment="orders", failure_type=None, confidence=0.3, unsure=True,
            reason="classifier top score 0.30 is below 0.5", model="some/other-model")
    assert log.view().stage == "abstained"
    log.add("incident_closed", outcome="abstained", diagnosis="D9")
    v = log.view()
    assert (v.stage, v.outcome, v.recovered) == ("abstained", "abstained", False)
    assert v.diagnosis["model"] == "some/other-model" and v.diagnosis["reason"].startswith("classifier top score")
    assert v.proposals == ()


def test_declined_incident_keeps_its_last_stage():
    log = Log()
    log.add("alert_fired", deployment="cache")
    proposal(log)
    log.add("transcript_turn", speaker="agent", text="apply karun?", t_end=log.t + 1)
    log.add("consent_changed", proposal="P1", state="declined", words="nahi ruko")
    log.add("incident_closed", outcome="declined", proposal="P1")
    v = log.view()
    assert (v.stage, v.outcome, v.proposals[0].state) == ("consent", "declined", "declined")


def test_expiry_covers_awaiting_unclear_and_blocked_only():
    for state in ("awaiting", "unclear", "blocked", "approved", "declined"):
        log = Log()
        log.add("alert_fired", deployment="cache")
        proposal(log)
        if state != "awaiting":
            log.add("consent_changed", proposal="P1", state=state, reason="r")
        created = log.events[1]["created"]
        before = log.view(now=created + 100).proposals[0]
        after = log.view(now=created + 601).proposals[0]
        assert before.state == state and before.expires_in_s == 500
        assert after.expires_in_s == 0
        assert after.state == ("expired" if state in ("awaiting", "unclear", "blocked") else state)


def test_old_proposed_event_name_is_read():
    log = Log()
    log.add("alert_fired", deployment="cache")
    log.add("proposed", proposal="P0", text="set image", why="typo")
    (p,) = log.view().proposals
    assert (p.id, p.state, p.created, p.expires) == ("P0", "awaiting", log.t, log.t + 600)
    assert log.view().stage == "propose"


def test_open_incident_picks_latest_open_and_stages_stay_in_vocabulary():
    log = Log()
    log.add("alert_fired", deployment="cache")
    log.add("incident_closed", outcome="unresolved")
    log.add("alert_fired", incident="I2", deployment="web")
    log.add("alert_fired", incident="I3", deployment="orders")
    views = reduce(log.events, log.t)
    assert open_incident(views).id == "I3"
    assert open_incident({"I1": views["I1"]}) is None
    assert all(v.stage in STAGES for v in views.values())
