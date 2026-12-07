"""Append-only audit records and safe, incident-scoped projections.

Operational audit rows may contain data that is useful only on the server.  Browser
responses must use :func:`redact_response` or :func:`read_incident` so they cannot
serialize credentials, approval tokens, raw command arguments, or internal paths.
"""
from __future__ import annotations

import json
import time
import uuid
from collections.abc import Iterable, Mapping
from typing import Any

from .config import RUNS

LOG = RUNS / "audit.jsonl"

INCIDENT_ID_FIELD = "incidentId"
CORRELATION_ID_FIELD = "correlationId"
REDACTED = "[REDACTED]"

# These are server-only fields, regardless of spelling convention.  They cover
# credentials, approval material, privileged command input, raw cluster output,
# and internal file references that must not cross the browser boundary.
_SENSITIVE_FIELD_NAMES = frozenset(
    {
        "apikey",
        "approvaltoken",
        "args",
        "authorization",
        "authorizationtoken",
        "command",
        "credential",
        "credentials",
        "env",
        "environment",
        "file",
        "filepath",
        "kubeconfig",
        "kubernetescredentials",
        "mcpconnection",
        "mcpendpoint",
        "mcpurl",
        "modelproviderkey",
        "out",
        "output",
        "patch",
        "patchcontent",
        "patchtoken",
        "providerkey",
        "rawcommand",
        "rawlogs",
        "rawtoolargs",
        "secret",
        "secrets",
        "token",
        "toolargs",
        "transcriptfile",
    }
)


def write(actor: str, action: str, **fields: Any) -> dict[str, Any]:
    """Append one legacy or lifecycle audit record.

    Lifecycle records must include both stable identifiers.  Existing operational
    records remain supported until their callers are moved to the incident service.
    """
    _validate_lifecycle_fields(fields)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "t": round(time.time(), 3),
        "id": uuid.uuid4().hex[:8],
        "actor": actor,
        "action": action,
        **fields,
    }
    with LOG.open("a", encoding="utf-8") as file:
        file.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    return rec


def write_lifecycle(
    actor: str,
    action: str,
    *,
    incident_id: str,
    correlation_id: str,
    **fields: Any,
) -> dict[str, Any]:
    """Append an incident lifecycle row with the required correlation fields."""
    _validate_identifier(incident_id, "incident_id")
    _validate_identifier(correlation_id, "correlation_id")
    if INCIDENT_ID_FIELD in fields or CORRELATION_ID_FIELD in fields:
        raise ValueError("lifecycle identifiers must be passed as incident_id and correlation_id")
    return write(
        actor,
        action,
        **{
            INCIDENT_ID_FIELD: incident_id,
            CORRELATION_ID_FIELD: correlation_id,
            **fields,
        },
    )


def read(since: float = 0.0) -> list[dict[str, Any]]:
    """Return raw server-side records written at or after ``since``."""
    if not LOG.exists():
        return []
    return [
        row
        for row in (json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip())
        if row["t"] >= since
    ]


def read_incident(
    incident_id: str,
    *,
    correlation_id: str | None = None,
    since: float = 0.0,
) -> list[dict[str, Any]]:
    """Return only redacted audit records belonging to one incident.

    A supplied correlation identifier is checked as well as the incident ID, which
    prevents an incorrectly correlated row from appearing in a report or replay.
    Historical rows without incident correlation are deliberately excluded.
    """
    _validate_identifier(incident_id, "incident_id")
    if correlation_id is not None:
        _validate_identifier(correlation_id, "correlation_id")
    return [
        redact_response(row)
        for row in read(since)
        if row.get(INCIDENT_ID_FIELD) == incident_id
        and (correlation_id is None or row.get(CORRELATION_ID_FIELD) == correlation_id)
    ]


def redact_response(value: Any, *, sensitive_values: Iterable[str] = ()) -> Any:
    """Return a JSON-safe copy with server-only response data removed.

    ``sensitive_values`` allows a caller to remove known runtime secrets that may
    occur inside otherwise displayable text.  Sensitive mapping keys are omitted,
    rather than replaced, so a browser client cannot infer the underlying value.
    """
    replacements = tuple(item for item in sensitive_values if isinstance(item, str) and item)
    return _redact(value, replacements)


def _redact(value: Any, sensitive_values: tuple[str, ...]) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): _redact(nested, sensitive_values)
            for key, nested in value.items()
            if not _is_sensitive_field(str(key))
        }
    if isinstance(value, list | tuple):
        return [_redact(item, sensitive_values) for item in value]
    if isinstance(value, str):
        redacted = value
        for secret in sensitive_values:
            redacted = redacted.replace(secret, REDACTED)
        return redacted
    return value


def _is_sensitive_field(name: str) -> bool:
    normalized = "".join(character for character in name.lower() if character.isalnum())
    return normalized in _SENSITIVE_FIELD_NAMES


def _validate_lifecycle_fields(fields: Mapping[str, Any]) -> None:
    has_incident_id = INCIDENT_ID_FIELD in fields
    has_correlation_id = CORRELATION_ID_FIELD in fields
    if has_incident_id != has_correlation_id:
        raise ValueError("lifecycle audit rows require both incidentId and correlationId")
    if has_incident_id:
        _validate_identifier(fields[INCIDENT_ID_FIELD], "incidentId")
        _validate_identifier(fields[CORRELATION_ID_FIELD], "correlationId")


def _validate_identifier(value: Any, name: str) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > 256 or any(char in value for char in "\r\n\x00"):
        raise ValueError(f"{name} must be a non-empty single-line string up to 256 characters")
