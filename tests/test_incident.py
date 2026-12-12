"""One alert opens one incident; every audit record written while it is open carries its id."""
import re

from oncall import alerts, audit, incident

ALERT = {"deployment": "orders", "why": "orders unavailable for 31s", "since": 1_000_000.0}


def test_open_writes_alert_fired_with_a_fresh_id():
    a = incident.open_incident(ALERT)
    b = incident.open_incident(ALERT)
    assert re.fullmatch(r"I[0-9A-F]{6}", a) and re.fullmatch(r"I[0-9A-F]{6}", b)
    assert a != b and incident.current() == b
    fired = [r for r in audit.read() if r["action"] == "alert_fired"]
    assert [r["incident"] for r in fired] == [a, b]
    assert {k: fired[0][k] for k in ALERT} == ALERT
    # the second alert closed the first incident instead of leaving two open
    assert [(r["incident"], r["outcome"]) for r in audit.read() if r["action"] == "incident_closed"] == [(a, "unresolved")]


def test_records_carry_the_open_incident_only_while_it_is_open():
    audit.write("agent", "before")
    iid = incident.open_incident(ALERT)
    audit.write("agent", "tool_call", tool="investigate", text="haan apply kar do, सही है")
    incident.close("recovered", proposal="P1")
    audit.write("agent", "after")
    recs = {r["action"]: r for r in audit.read()}
    assert "incident" not in recs["before"] and "incident" not in recs["after"]
    assert recs["tool_call"]["incident"] == iid and recs["tool_call"]["text"] == "haan apply kar do, सही है"
    assert recs["incident_closed"]["incident"] == iid
    assert recs["incident_closed"]["outcome"] == "recovered" and recs["incident_closed"]["proposal"] == "P1"
    assert incident.current() is None


def test_close_without_an_open_incident_writes_nothing():
    incident.close("unresolved")
    assert audit.read() == []


def test_wait_for_alert_opens_an_incident_and_returns_the_alert(monkeypatch):
    monkeypatch.setattr(alerts, "firing", lambda: dict(ALERT))
    a = alerts.wait_for_alert(timeout_s=5, poll_s=0)
    assert a == {**ALERT, "incident": incident.current()}
    assert [r["incident"] for r in audit.read() if r["action"] == "alert_fired"] == [a["incident"]]
