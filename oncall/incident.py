"""The open incident for this process. One alert opens one incident; every audit record written while it is
open carries its id (audit.write adds it), and close() ends it with an outcome."""
from __future__ import annotations

import secrets, threading

from . import audit

_LOCK = threading.Lock()
_CURRENT: str | None = None
_ISSUED: set[str] = set()      # ids handed out by this process, so a new alert never reuses one


def _new_id() -> str:
    while True:
        iid = "I" + secrets.token_hex(3).upper()
        if iid not in _ISSUED:
            _ISSUED.add(iid)
            return iid


def current() -> str | None:
    return _CURRENT


def open_incident(alert: dict) -> str:
    """Start a new incident for a firing alert and write `alert_fired` with its id and the alert fields.
    A still-open earlier incident is closed as unresolved first, so two incidents never overlap."""
    global _CURRENT
    with _LOCK:
        if _CURRENT is not None:
            audit.write("agent", "incident_closed", outcome="unresolved", reason="a new alert fired")
        _CURRENT = _new_id()
        audit.write("alertmanager", "alert_fired", **{k: v for k, v in alert.items() if k != "incident"})
        return _CURRENT


def close(outcome: str, **fields) -> None:
    """Write `incident_closed` with the outcome (recovered, abstained, declined, unresolved) and clear the
    open incident. Does nothing when no incident is open."""
    global _CURRENT
    with _LOCK:
        if _CURRENT is None:
            return
        audit.write("agent", "incident_closed", outcome=outcome, **fields)
        _CURRENT = None


def _reset() -> None:
    """Forget the open incident (tests only)."""
    global _CURRENT
    with _LOCK:
        _CURRENT = None
