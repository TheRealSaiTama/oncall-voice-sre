"""Call and transcript events written by the voice bot (Requirement 4), tested through the pure helpers."""
from pipecat.runner.types import SmallWebRTCRunnerArguments, WebSocketRunnerArguments

from oncall import audit, incident
from oncall.tools import Session
from oncall.voice.bot import record_call_ended, record_call_started, record_turn, transport_name

ALERT = {"deployment": "orders", "why": "orders unavailable for 31s", "since": 1_000_000.0}


def _events(action):
    return [r for r in audit.read() if r["action"] == action]


def test_transport_name():
    assert transport_name(SmallWebRTCRunnerArguments(webrtc_connection=None)) == "webrtc"
    assert transport_name(WebSocketRunnerArguments(websocket=None)) == "twilio"


def test_call_started_and_ended_carry_incident_transport_and_duration():
    iid = incident.open_incident(ALERT)
    started = record_call_started("webrtc", ALERT, t=100.0)
    record_call_ended(started, "runs/call-1.jsonl", t=142.25)
    [s], [e] = _events("call_started"), _events("call_ended")
    assert s["incident"] == iid and s["transport"] == "webrtc"
    assert e["incident"] == iid and e["duration_s"] == 42.25 and e["transcript_file"] == "runs/call-1.jsonl"


def test_call_ended_without_connect_has_zero_duration():
    record_call_ended(None, "runs/call-2.jsonl", t=5.0)
    assert _events("call_ended")[0]["duration_s"] == 0.0


def test_record_turn_round_trips_devanagari_and_updates_transcript_and_note():
    iid = incident.open_incident(ALERT)
    s, notes = Session(sie=None, voice=True), []
    said = "orders ka memory limit 64Mi hai, 256Mi kar dun? apply karun?"
    heard = "हाँ, apply कर दो"
    record_turn(s, "agent", said, 10.5, note=lambda r, t: notes.append((r, t)))
    record_turn(s, "engineer", heard, 12.0, note=lambda r, t: notes.append((r, t)))
    turns = _events("transcript_turn")
    assert [(r["speaker"], r["text"], r["t_end"], r["incident"]) for r in turns] == [
        ("agent", said, 10.5, iid), ("engineer", heard, 12.0, iid)]
    assert s.transcript == [("agent", said, 10.5), ("engineer", heard, 12.0)]
    assert notes == [("agent", said), ("engineer", heard)]
    assert heard in audit.LOG.read_text(encoding="utf-8")   # stored as UTF-8 text, not \u escapes


def test_empty_turn_writes_nothing():
    s = Session(sie=None)
    assert record_turn(s, "engineer", "", 1.0) is None
    assert s.transcript == [] and _events("transcript_turn") == []
