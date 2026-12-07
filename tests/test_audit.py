from __future__ import annotations

import json
import time

import pytest

from oncall import audit
from oncall.browser_api import API_PREFIX, ApiResult, BrowserApiFacade, DemoIdentityResolver, sign_demo_identity
from oncall.incident_store import IncidentStore


SIGNING_SECRET = "test-demo-identity-secret-that-is-long-enough"


# Validates: Requirements 2.3, 3.3, 5.4, 7.2, 9.3, 10.1

def _identity() -> str:
    return sign_demo_identity(
        {
            "actorId": "engineer-7",
            "displayName": "Avery Engineer",
            "roles": ["viewer"],
            "exp": time.time() + 60,
        },
        SIGNING_SECRET,
    )


def _request(app, path: str):
    captured = {}

    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)

    body = b"".join(
        app(
            {
                "REQUEST_METHOD": "GET",
                "PATH_INFO": path,
                "HTTP_X_DEMO_IDENTITY": _identity(),
            },
            start_response,
        )
    )
    return captured, json.loads(body)


def test_incident_lifecycle_audit_rows_are_correlated_and_queryable(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG", tmp_path / "audit.jsonl")
    store = IncidentStore(tmp_path / "incident-store.sqlite3")
    incident = store.create_incident(
        incident_id="inc_orders_001", correlation_id="corr_orders_001", stage="incoming-call"
    )
    store.append_event(incident.incident_id, "call.state.changed", {"state": "ringing"}, event_id="evt_001")
    store.upsert_proposal(incident.incident_id, "proposal_001", {"patchHash": "hash_001"}, status="pending")
    store.upsert_voice_session(incident.incident_id, "voice_001", {"transport": "webrtc"}, status="connected")
    store.upsert_report(incident.incident_id, "report_001", {"summary": "Recovered"}, status="complete")
    store.create_replay(incident.incident_id, "replay_001", "checksum_001", {"timeline": []})
    store.close()

    records = audit.read_incident(incident.incident_id, correlation_id=incident.correlation_id)

    assert [record["action"] for record in records] == [
        "incident_created",
        "incident_event_recorded",
        "proposal_recorded",
        "voice_session_recorded",
        "report_recorded",
        "replay_created",
    ]
    assert all(record["incidentId"] == incident.incident_id for record in records)
    assert all(record["correlationId"] == incident.correlation_id for record in records)
    assert audit.read_incident(incident.incident_id, correlation_id="corr_other") == []


def test_lifecycle_audit_records_require_both_identifiers(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "LOG", tmp_path / "audit.jsonl")

    with pytest.raises(ValueError, match="both incidentId and correlationId"):
        audit.write("browser-api", "incident_created", incidentId="inc_orders_001")

    with pytest.raises(ValueError, match="incident_id"):
        audit.write_lifecycle(
            "browser-api", "incident_created", incident_id="", correlation_id="corr_orders_001"
        )


def test_redaction_removes_sensitive_fields_and_known_secret_values():
    response = audit.redact_response(
        {
            "incidentId": "inc_orders_001",
            "correlationId": "corr_orders_001",
            "patchHash": "hash_001",
            "approval": {"token": "approval-secret", "status": "approved"},
            "toolArgs": {"command": "kubectl get secret"},
            "nested": [{"output": "raw kubectl output"}, {"note": "contains runtime-secret"}],
            "transcriptFile": "C:/private/runs/call.jsonl",
        },
        sensitive_values=("runtime-secret",),
    )

    assert response == {
        "incidentId": "inc_orders_001",
        "correlationId": "corr_orders_001",
        "patchHash": "hash_001",
        "approval": {"status": "approved"},
        "nested": [{}, {"note": "contains [REDACTED]"}],
    }


def test_browser_facade_redacts_handler_data_before_serialization():
    app = BrowserApiFacade(DemoIdentityResolver(SIGNING_SECRET))
    app.add_route(
        "GET",
        f"{API_PREFIX}/redaction-fixture",
        lambda request: ApiResult(
            data={"status": "safe", "apiKey": "provider-secret", "details": {"args": ["get", "pods"]}}
        ),
        required_roles=("viewer",),
    )

    captured, body = _request(app, f"{API_PREFIX}/redaction-fixture")

    assert captured["status"] == "200 OK"
    assert body["data"] == {"status": "safe", "details": {}}
