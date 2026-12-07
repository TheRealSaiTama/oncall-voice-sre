"""Durable, incident-scoped records for the Browser API projection layer.

The store deliberately persists only opaque identifiers and JSON-safe projection data.
It is not an HTTP layer and it does not execute operational actions.  SQLite makes the
hackathon demo durable across Browser API requests and voice-process restarts while
keeping incident event versions transactionally ordered.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from . import audit
from .config import RUNS


DEFAULT_DATABASE_PATH = RUNS / "incident-store.sqlite3"


class IncidentStoreError(RuntimeError):
    """Base error for durable incident-store operations."""


class IncidentNotFoundError(IncidentStoreError):
    """Raised when a requested incident is not present."""


class StorageConflictError(IncidentStoreError):
    """Raised when an immutable record or stable identifier conflicts."""


@dataclass(frozen=True)
class IncidentRecord:
    incident_id: str
    correlation_id: str
    stage: str
    version: int
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class IncidentEventRecord:
    event_id: str
    incident_id: str
    correlation_id: str
    version: int
    event_type: str
    occurred_at: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class ProjectionRecord:
    """A durable child record whose payload belongs to one incident."""

    record_id: str
    incident_id: str
    correlation_id: str
    version: int
    status: str | None
    created_at: str
    updated_at: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class ReplayRecord:
    replay_id: str
    incident_id: str
    correlation_id: str
    version: int
    created_at: str
    checksum: str
    payload: dict[str, Any]


class IncidentStore:
    """SQLite-backed incident storage with stable identity and ordered versions.

    Callers provide stable external child-record identifiers when one exists.  The
    store generates opaque IDs only when the caller has no source identifier.
    Every externally visible incident change should be accompanied by
    :meth:`append_event`, whose version becomes the incident's current version.
    """

    def __init__(self, database_path: Path | str = DEFAULT_DATABASE_PATH) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.database_path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._lock = threading.RLock()
        self._initialize_schema()

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def __enter__(self) -> "IncidentStore":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def create_incident(
        self,
        *,
        stage: str,
        incident_id: str | None = None,
        correlation_id: str | None = None,
        occurred_at: str | None = None,
    ) -> IncidentRecord:
        """Create an incident with stable opaque IDs and initial version zero."""
        _require_text(stage, "stage")
        incident_id = incident_id or _new_id("inc")
        correlation_id = correlation_id or _new_id("corr")
        _require_text(incident_id, "incident_id")
        _require_text(correlation_id, "correlation_id")
        timestamp = occurred_at or _utc_timestamp()

        with self._transaction() as connection:
            try:
                connection.execute(
                    """
                    INSERT INTO incidents (
                        incident_id, correlation_id, stage, version, created_at, updated_at
                    ) VALUES (?, ?, ?, 0, ?, ?)
                    """,
                    (incident_id, correlation_id, stage, timestamp, timestamp),
                )
            except sqlite3.IntegrityError as error:
                raise StorageConflictError("incident or correlation identifier already exists") from error
        record = IncidentRecord(incident_id, correlation_id, stage, 0, timestamp, timestamp)
        audit.write_lifecycle(
            "browser-api",
            "incident_created",
            incident_id=record.incident_id,
            correlation_id=record.correlation_id,
            stage=record.stage,
        )
        return record

    def get_incident(self, incident_id: str) -> IncidentRecord:
        row = self._connection.execute(
            """SELECT incident_id, correlation_id, stage, version, created_at, updated_at
               FROM incidents WHERE incident_id = ?""",
            (incident_id,),
        ).fetchone()
        if row is None:
            raise IncidentNotFoundError(f"incident {incident_id!r} was not found")
        return _incident_from_row(row)

    def append_event(
        self,
        incident_id: str,
        event_type: str,
        payload: Mapping[str, Any],
        *,
        occurred_at: str | None = None,
        event_id: str | None = None,
        stage: str | None = None,
    ) -> IncidentEventRecord:
        """Append one ordered event and atomically advance the incident version."""
        _require_text(event_type, "event_type")
        if stage is not None:
            _require_text(stage, "stage")
        event_id = event_id or _new_id("evt")
        _require_text(event_id, "event_id")
        encoded_payload = _encode_payload(payload)
        timestamp = occurred_at or _utc_timestamp()

        with self._transaction() as connection:
            incident = connection.execute(
                "SELECT correlation_id, version, stage FROM incidents WHERE incident_id = ?", (incident_id,)
            ).fetchone()
            if incident is None:
                raise IncidentNotFoundError(f"incident {incident_id!r} was not found")
            version = int(incident["version"]) + 1
            next_stage = stage or str(incident["stage"])
            try:
                connection.execute(
                    """
                    INSERT INTO incident_events (
                        event_id, incident_id, correlation_id, version, event_type, occurred_at, payload
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (event_id, incident_id, incident["correlation_id"], version, event_type, timestamp, encoded_payload),
                )
            except sqlite3.IntegrityError as error:
                raise StorageConflictError("incident event identifier already exists") from error
            connection.execute(
                "UPDATE incidents SET stage = ?, version = ?, updated_at = ? WHERE incident_id = ?",
                (next_stage, version, timestamp, incident_id),
            )
        record = IncidentEventRecord(
            event_id=event_id,
            incident_id=incident_id,
            correlation_id=str(incident["correlation_id"]),
            version=version,
            event_type=event_type,
            occurred_at=timestamp,
            payload=json.loads(encoded_payload),
        )
        audit.write_lifecycle(
            "browser-api",
            "incident_event_recorded",
            incident_id=record.incident_id,
            correlation_id=record.correlation_id,
            eventId=record.event_id,
            eventType=record.event_type,
            version=record.version,
            stage=next_stage,
        )
        return record

    def events_after(self, incident_id: str, version: int = 0) -> list[IncidentEventRecord]:
        """Return the incident's event history in strictly increasing version order."""
        self.get_incident(incident_id)
        rows = self._connection.execute(
            """
            SELECT event_id, incident_id, correlation_id, version, event_type, occurred_at, payload
            FROM incident_events
            WHERE incident_id = ? AND version > ?
            ORDER BY version ASC
            """,
            (incident_id, version),
        ).fetchall()
        return [_event_from_row(row) for row in rows]

    def upsert_proposal(
        self,
        incident_id: str,
        proposal_id: str,
        payload: Mapping[str, Any],
        *,
        status: str | None = None,
        occurred_at: str | None = None,
    ) -> ProjectionRecord:
        """Persist a public proposal projection without any approval token field."""
        return self._upsert_projection(
            "proposals",
            "proposal_id",
            incident_id,
            proposal_id,
            payload,
            status=status,
            occurred_at=occurred_at,
            audit_action="proposal_recorded",
        )

    def get_proposal(self, proposal_id: str) -> ProjectionRecord:
        return self._get_projection("proposals", "proposal_id", proposal_id)

    def upsert_voice_session(
        self,
        incident_id: str,
        voice_session_id: str,
        payload: Mapping[str, Any],
        *,
        status: str | None = None,
        occurred_at: str | None = None,
    ) -> ProjectionRecord:
        return self._upsert_projection(
            "voice_sessions",
            "voice_session_id",
            incident_id,
            voice_session_id,
            payload,
            status=status,
            occurred_at=occurred_at,
            audit_action="voice_session_recorded",
        )

    def get_voice_session(self, voice_session_id: str) -> ProjectionRecord:
        return self._get_projection("voice_sessions", "voice_session_id", voice_session_id)

    def upsert_report(
        self,
        incident_id: str,
        report_id: str,
        payload: Mapping[str, Any],
        *,
        status: str | None = None,
        occurred_at: str | None = None,
    ) -> ProjectionRecord:
        return self._upsert_projection(
            "reports",
            "report_id",
            incident_id,
            report_id,
            payload,
            status=status,
            occurred_at=occurred_at,
            audit_action="report_recorded",
        )

    def get_report(self, report_id: str) -> ProjectionRecord:
        return self._get_projection("reports", "report_id", report_id)

    def create_replay(
        self,
        incident_id: str,
        replay_id: str,
        checksum: str,
        payload: Mapping[str, Any],
        *,
        occurred_at: str | None = None,
    ) -> ReplayRecord:
        """Persist an immutable replay source; duplicate IDs can only represent identical data."""
        _require_text(replay_id, "replay_id")
        _require_text(checksum, "checksum")
        encoded_payload = _encode_payload(payload)
        timestamp = occurred_at or _utc_timestamp()
        with self._transaction() as connection:
            incident = self._incident_row(connection, incident_id)
            existing = connection.execute(
                "SELECT * FROM replays WHERE replay_id = ?", (replay_id,)
            ).fetchone()
            if existing is not None:
                if (
                    existing["incident_id"] == incident_id
                    and existing["checksum"] == checksum
                    and existing["payload"] == encoded_payload
                ):
                    return _replay_from_row(existing)
                raise StorageConflictError("replay records are immutable")
            connection.execute(
                """
                INSERT INTO replays (
                    replay_id, incident_id, correlation_id, version, created_at, checksum, payload
                ) VALUES (?, ?, ?, 1, ?, ?, ?)
                """,
                (replay_id, incident_id, incident["correlation_id"], timestamp, checksum, encoded_payload),
            )
        record = ReplayRecord(
            replay_id,
            incident_id,
            str(incident["correlation_id"]),
            1,
            timestamp,
            checksum,
            json.loads(encoded_payload),
        )
        audit.write_lifecycle(
            "browser-api",
            "replay_created",
            incident_id=record.incident_id,
            correlation_id=record.correlation_id,
            replayId=record.replay_id,
            checksum=record.checksum,
        )
        return record

    def get_replay(self, replay_id: str) -> ReplayRecord:
        row = self._connection.execute("SELECT * FROM replays WHERE replay_id = ?", (replay_id,)).fetchone()
        if row is None:
            raise IncidentStoreError(f"replay {replay_id!r} was not found")
        return _replay_from_row(row)

    def list_replays(self, incident_id: str) -> list[ReplayRecord]:
        self.get_incident(incident_id)
        rows = self._connection.execute(
            "SELECT * FROM replays WHERE incident_id = ? ORDER BY created_at ASC, replay_id ASC", (incident_id,)
        ).fetchall()
        return [_replay_from_row(row) for row in rows]

    def _upsert_projection(
        self,
        table: str,
        id_column: str,
        incident_id: str,
        record_id: str,
        payload: Mapping[str, Any],
        *,
        status: str | None,
        occurred_at: str | None,
        audit_action: str,
    ) -> ProjectionRecord:
        _require_text(record_id, id_column)
        if status is not None:
            _require_text(status, "status")
        encoded_payload = _encode_payload(payload)
        timestamp = occurred_at or _utc_timestamp()
        with self._transaction() as connection:
            incident = self._incident_row(connection, incident_id)
            existing = connection.execute(f"SELECT * FROM {table} WHERE {id_column} = ?", (record_id,)).fetchone()
            if existing is not None and existing["incident_id"] != incident_id:
                raise StorageConflictError("stable child record identifier belongs to another incident")
            version = 1 if existing is None else int(existing["version"]) + 1
            created_at = timestamp if existing is None else str(existing["created_at"])
            connection.execute(
                f"""
                INSERT INTO {table} (
                    {id_column}, incident_id, correlation_id, version, status, created_at, updated_at, payload
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT({id_column}) DO UPDATE SET
                    correlation_id = excluded.correlation_id,
                    version = excluded.version,
                    status = excluded.status,
                    updated_at = excluded.updated_at,
                    payload = excluded.payload
                """,
                (record_id, incident_id, incident["correlation_id"], version, status, created_at, timestamp, encoded_payload),
            )
        record = ProjectionRecord(
            record_id,
            incident_id,
            str(incident["correlation_id"]),
            version,
            status,
            created_at,
            timestamp,
            json.loads(encoded_payload),
        )
        audit.write_lifecycle(
            "browser-api",
            audit_action,
            incident_id=record.incident_id,
            correlation_id=record.correlation_id,
            recordId=record.record_id,
            status=record.status,
            version=record.version,
        )
        return record

    def _get_projection(self, table: str, id_column: str, record_id: str) -> ProjectionRecord:
        row = self._connection.execute(f"SELECT * FROM {table} WHERE {id_column} = ?", (record_id,)).fetchone()
        if row is None:
            raise IncidentStoreError(f"{id_column} {record_id!r} was not found")
        return _projection_from_row(row, id_column)

    @staticmethod
    def _incident_row(connection: sqlite3.Connection, incident_id: str) -> sqlite3.Row:
        row = connection.execute(
            "SELECT incident_id, correlation_id FROM incidents WHERE incident_id = ?", (incident_id,)
        ).fetchone()
        if row is None:
            raise IncidentNotFoundError(f"incident {incident_id!r} was not found")
        return row

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                self._connection.execute("BEGIN IMMEDIATE")
                yield self._connection
            except Exception:
                self._connection.rollback()
                raise
            else:
                self._connection.commit()

    def _initialize_schema(self) -> None:
        with self._transaction() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    correlation_id TEXT NOT NULL UNIQUE,
                    stage TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version >= 0),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS incident_events (
                    event_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
                    correlation_id TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    event_type TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    UNIQUE (incident_id, version)
                );
                CREATE INDEX IF NOT EXISTS incident_events_by_incident_version
                    ON incident_events (incident_id, version);
                CREATE TABLE IF NOT EXISTS proposals (
                    proposal_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
                    correlation_id TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    status TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS voice_sessions (
                    voice_session_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
                    correlation_id TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    status TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reports (
                    report_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
                    correlation_id TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version > 0),
                    status TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS replays (
                    replay_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL REFERENCES incidents(incident_id),
                    correlation_id TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version = 1),
                    created_at TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS replays_by_incident ON replays (incident_id, created_at);
                """
            )


def _incident_from_row(row: sqlite3.Row) -> IncidentRecord:
    return IncidentRecord(
        incident_id=str(row["incident_id"]),
        correlation_id=str(row["correlation_id"]),
        stage=str(row["stage"]),
        version=int(row["version"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _event_from_row(row: sqlite3.Row) -> IncidentEventRecord:
    return IncidentEventRecord(
        event_id=str(row["event_id"]),
        incident_id=str(row["incident_id"]),
        correlation_id=str(row["correlation_id"]),
        version=int(row["version"]),
        event_type=str(row["event_type"]),
        occurred_at=str(row["occurred_at"]),
        payload=json.loads(str(row["payload"])),
    )


def _projection_from_row(row: sqlite3.Row, id_column: str) -> ProjectionRecord:
    return ProjectionRecord(
        record_id=str(row[id_column]),
        incident_id=str(row["incident_id"]),
        correlation_id=str(row["correlation_id"]),
        version=int(row["version"]),
        status=str(row["status"]) if row["status"] is not None else None,
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
        payload=json.loads(str(row["payload"])),
    )


def _replay_from_row(row: sqlite3.Row) -> ReplayRecord:
    return ReplayRecord(
        replay_id=str(row["replay_id"]),
        incident_id=str(row["incident_id"]),
        correlation_id=str(row["correlation_id"]),
        version=int(row["version"]),
        created_at=str(row["created_at"]),
        checksum=str(row["checksum"]),
        payload=json.loads(str(row["payload"])),
    )


def _encode_payload(payload: Mapping[str, Any]) -> str:
    if not isinstance(payload, Mapping):
        raise TypeError("payload must be a mapping")
    try:
        return json.dumps(dict(payload), ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError("payload must be JSON serializable") from error


def _require_text(value: str, name: str) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > 256 or any(char in value for char in "\r\n\x00"):
        raise ValueError(f"{name} must be a non-empty single-line string up to 256 characters")


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
