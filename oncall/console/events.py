"""Tail runs/audit.jsonl and number its events by line.

Event ids are 1-based line numbers. The log is append-only, so ids strictly increase and stay the same
across restarts, which is what Last-Event-ID resume needs (Requirements 3.2, 3.3). Every event comes from
the log itself (Requirement 3.5).
"""
from __future__ import annotations
import bisect, json, os, threading
from pathlib import Path


class EventLog:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._reset()

    def _reset(self) -> None:
        self._events: list[dict] = []
        self._ids: list[int] = []     # parallel to _events, for bisect in since()
        self._offset = 0              # bytes of the file consumed, up to the end of the last complete line
        self._partial = b""           # a trailing line still being written; parsed once its "\n" arrives
        self._line = 0                # number of complete lines seen
        self._identity = None         # (st_dev, st_ino) of the file we have been reading
        self.skipped = 0              # lines that were not valid UTF-8 JSON objects; they still use up an id

    def poll(self) -> list[dict]:
        """Return the events on complete lines written since the last poll."""
        with self._lock:
            try:
                st = os.stat(self.path)
            except FileNotFoundError:
                if self._identity is not None or self._offset:
                    self._reset()     # the log was removed; start over when it comes back
                return []
            identity = (st.st_dev, st.st_ino)
            consumed = self._offset + len(self._partial)
            if (self._identity is not None and identity != self._identity) or st.st_size < consumed:
                self._reset()         # truncated or replaced: the old ids no longer describe this file
                consumed = 0
            self._identity = identity
            if st.st_size == consumed:
                return []
            with open(self.path, "rb") as f:
                f.seek(consumed)
                data = self._partial + f.read()
            *lines, self._partial = data.split(b"\n")
            new = []
            for raw in lines:
                self._offset += len(raw) + 1
                self._line += 1
                ev = self._parse(raw)
                if ev is None:
                    self.skipped += 1
                    continue
                ev["id"] = self._line
                self._events.append(ev)
                self._ids.append(self._line)
                new.append(ev)
            return new

    @staticmethod
    def _parse(raw: bytes) -> dict | None:
        try:
            rec = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return None
        if not isinstance(rec, dict):
            return None
        if "id" in rec:
            rec["audit_id"] = rec.pop("id")   # the writer's own record id; "id" is the event id from here on
        return rec

    def since(self, last_id: int) -> list[dict]:
        """Every event with id greater than last_id, in id order, including lines written just now."""
        with self._lock:
            self.poll()
            return self._events[bisect.bisect_right(self._ids, last_id):]

    def all(self) -> list[dict]:
        with self._lock:
            self.poll()
            return list(self._events)
