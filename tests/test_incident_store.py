from __future__ import annotations

import pytest

from oncall.incident_store import IncidentStore, StorageConflictError


# Validates: Requirements 4.3, 5.2, 7.2, 8.1, 9.3, 10.1

def test_incident_identity_and_event_versions_survive_reopening_store(tmp_path):
    database = tmp_path / "incident-store.sqlite3"

    with IncidentStore(database) as store:
        incident = store.create_incident(
            incident_id="inc_orders_001",
            correlation_id="corr_alert_001",
            stage="incoming-call",
            occurred_at="2026-12-07T18:00:00.000Z",
        )
        first_event = store.append_event(
            incident.incident_id,
            "call.state.changed",
            {"state": "ringing"},
            event_id="evt_001",
            occurred_at="2026-12-07T18:00:01.000Z",
        )
        second_event = store.append_event(
            incident.incident_id,
            "incident.stage.changed",
            {"stage": "investigate"},
            event_id="evt_002",
            stage="investigate",
            occurred_at="2026-12-07T18:00:02.000Z",
        )

    with IncidentStore(database) as reopened:
        restored = reopened.get_incident("inc_orders_001")
        events = reopened.events_after("inc_orders_001")

    assert restored.correlation_id == "corr_alert_001"
    assert restored.version == 2
    assert restored.stage == "investigate"
    assert [(event.event_id, event.version, event.correlation_id) for event in events] == [
        (first_event.event_id, 1, "corr_alert_001"),
        (second_event.event_id, 2, "corr_alert_001"),
    ]


def test_proposal_voice_session_and_report_keep_stable_incident_correlation(tmp_path):
    store = IncidentStore(tmp_path / "incident-store.sqlite3")
    incident = store.create_incident(
        incident_id="inc_orders_001", correlation_id="corr_alert_001", stage="consent"
    )

    proposal = store.upsert_proposal(
        incident.incident_id,
        "proposal_001",
        {"patchHash": "abc123", "rationale": "Revert the invalid configuration."},
        status="awaiting_voice_consent",
    )
    proposal_update = store.upsert_proposal(
        incident.incident_id,
        "proposal_001",
        {"patchHash": "abc123", "rationale": "Revert the invalid configuration."},
        status="approved",
    )
    voice = store.upsert_voice_session(
        incident.incident_id, "voice_001", {"transport": "webrtc"}, status="connected"
    )
    report = store.upsert_report(
        incident.incident_id, "report_001", {"summary": "Orders recovered."}, status="complete"
    )
    store.close()

    assert proposal.correlation_id == incident.correlation_id
    assert proposal.version == 1
    assert proposal_update.version == 2
    assert voice.correlation_id == incident.correlation_id
    assert report.correlation_id == incident.correlation_id


def test_child_record_identifier_cannot_move_between_incidents(tmp_path):
    store = IncidentStore(tmp_path / "incident-store.sqlite3")
    first = store.create_incident(incident_id="inc_orders_001", correlation_id="corr_alert_001", stage="consent")
    second = store.create_incident(incident_id="inc_redis_001", correlation_id="corr_alert_002", stage="consent")
    store.upsert_proposal(first.incident_id, "proposal_001", {"patchHash": "abc123"})

    with pytest.raises(StorageConflictError, match="another incident"):
        store.upsert_proposal(second.incident_id, "proposal_001", {"patchHash": "abc123"})

    store.close()


def test_replay_records_are_immutable_and_scoped_to_their_incident(tmp_path):
    store = IncidentStore(tmp_path / "incident-store.sqlite3")
    incident = store.create_incident(
        incident_id="inc_orders_001", correlation_id="corr_alert_001", stage="recovered"
    )
    replay = store.create_replay(
        incident.incident_id,
        "replay_001",
        "checksum_001",
        {"timeline": [{"version": 1, "event": "alert"}]},
    )

    identical = store.create_replay(
        incident.incident_id,
        "replay_001",
        "checksum_001",
        {"timeline": [{"version": 1, "event": "alert"}]},
    )
    with pytest.raises(StorageConflictError, match="immutable"):
        store.create_replay(
            incident.incident_id,
            "replay_001",
            "checksum_002",
            {"timeline": [{"version": 2, "event": "recovered"}]},
        )

    store.close()
    assert replay == identical
    assert replay.version == 1
    assert replay.correlation_id == incident.correlation_id
