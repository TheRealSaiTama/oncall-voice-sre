"""Console API event stream, GET /api/events (console-api Requirements 3.1, 3.3, 3.4, 3.6): a real server on a free
loopback port, a temporary audit log, and raw-socket clients read by a background thread so no test can hang."""
import contextlib
import json
import queue
import secrets
import socket
import threading
import time

import pytest

from oncall import console_api
from oncall.console import redact as redact_mod
from oncall.console.events import EventLog

T0 = time.time() - 10_000
ALLOWED = "http://localhost:3000"
KEY = "sk-" + secrets.token_hex(12)


def rec(action, t, iid=None, **f):
    r = {"t": t, "id": secrets.token_hex(4), "actor": "agent", "action": action, **f}
    if iid:
        r["incident"] = iid
    return r


def write_log(path, records):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")


def append(path, record):
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


CLOSED = [rec("alert_fired", T0, "I1", deployment="orders"), rec("call_started", T0 + 1, "I1"),
          rec("incident_closed", T0 + 60, "I1", outcome="declined")]
OPEN = [rec("alert_fired", T0 + 100, "IOPEN", deployment="orders"),
        rec("call_started", T0 + 101, "IOPEN", transport="webrtc"),
        rec("tool_call", T0 + 102, tool="get_pods"),                                  # untagged, mid-incident
        rec("transcript_turn", T0 + 103, "IOPEN", speaker="engineer", text="orders नीचे है, haan dekho"),
        rec("transcript_turn", T0 + 104, "IOPEN", speaker="engineer", text=f"key is {KEY}")]


@contextlib.contextmanager
def serve(log, keepalive=60.0):
    srv = console_api.make_server("127.0.0.1:0", log)
    srv.app.sse_poll = 0.05
    srv.app.sse_keepalive = keepalive
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    try:
        yield srv
    finally:
        srv.shutdown()
        srv.server_close()


class Stream:
    """One SSE connection. A daemon thread parses blocks into a queue; None marks the end of the stream."""

    def __init__(self, srv, path="/api/events", headers=None):
        host, port = srv.server_address[:2]
        self.sock = socket.create_connection((host, port), timeout=10)
        lines = [f"GET {path} HTTP/1.1", f"Host: {host}:{port}", "Accept: text/event-stream"]
        lines += [f"{k}: {v}" for k, v in (headers or {}).items()]
        self.sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("utf-8"))
        self.f = self.sock.makefile("rb")
        self.status = int(self.f.readline().split()[1])
        self.headers = {}
        while (line := self.f.readline().decode("latin-1").rstrip("\r\n")):
            k, _, v = line.partition(":")
            self.headers[k.strip().lower()] = v.strip()
        self.q: queue.Queue = queue.Queue()
        if self.status == 200:                                              # otherwise read it with body()
            threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        block = []
        try:
            for raw in self.f:
                line = raw.decode("utf-8").rstrip("\n")
                if line:
                    block.append(line)
                elif block:
                    self.q.put(parse(block))
                    block = []
        except (OSError, ValueError):
            pass
        self.q.put(None)

    def next(self, timeout=2.0):
        return self.q.get(timeout=timeout)

    def events(self, n, timeout=2.0):
        """The next n event blocks, skipping retry and keep-alive blocks."""
        out, deadline = [], time.monotonic() + timeout
        while len(out) < n:
            b = self.next(max(0.01, deadline - time.monotonic()))
            assert b is not None, "stream ended early"
            if "id" in b:
                out.append(b)
        return out

    def body(self):
        data = b""
        while chunk := self.f.read1(4096):
            data += chunk
        return data

    def close(self):
        with contextlib.suppress(OSError):
            self.sock.shutdown(socket.SHUT_RDWR)
        self.f.close()
        self.sock.close()


def parse(block):
    out = {}
    for line in block:
        if line.startswith(":"):
            out["comment"] = line[1:].strip()
            continue
        k, _, v = line.partition(":")
        v = v[1:] if v.startswith(" ") else v
        out[k] = int(v) if k in ("id", "retry") else json.loads(v) if k == "data" else v
    return out


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setattr(redact_mod, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    path = tmp_path / "audit.jsonl"
    write_log(path, CLOSED + OPEN)
    return path


@pytest.fixture
def streams():
    opened = []
    yield lambda *a, **kw: opened.append(Stream(*a, **kw)) or opened[-1]
    for s in opened:
        s.close()


def test_fresh_connect_replays_the_open_incident(log, streams):
    with serve(log) as srv:
        s = streams(srv, headers={"Origin": ALLOWED})
        assert s.status == 200
        assert s.headers["content-type"].startswith("text/event-stream")
        assert s.headers["cache-control"] == "no-cache" and s.headers["x-accel-buffering"] == "no"
        assert s.headers["access-control-allow-origin"] == ALLOWED
        assert s.next() == {"retry": 2000}

        got = s.events(len(OPEN))
        assert [b["id"] for b in got] == [4, 5, 6, 7, 8]                    # contiguous from the alert, line 4
        assert [b["event"] for b in got] == [r["action"] for r in OPEN]
        assert all(b["data"]["id"] == b["id"] for b in got)
        assert got[0]["data"]["incident"] == "IOPEN"
        assert got[3]["data"]["text"] == "orders नीचे है, haan dekho"        # UTF-8, unchanged
        assert got[4]["data"]["text"] == "***"                              # held a key: redacted
        with pytest.raises(queue.Empty):                                    # nothing else until the log grows
            s.next(0.3)


def test_fresh_connect_without_open_incident_sends_no_history(log, streams):
    write_log(log, CLOSED)
    with serve(log) as srv:
        s = streams(srv)
        assert s.next() == {"retry": 2000}
        with pytest.raises(queue.Empty):
            s.next(0.3)
        append(log, rec("alert_fired", time.time(), "I2"))
        (b,) = s.events(1)
        assert b["id"] == len(CLOSED) + 1 and b["event"] == "alert_fired"


def test_since_and_last_event_id_resume_exactly(log, streams):
    all_ids = [e["id"] for e in EventLog(log).all()]
    with serve(log) as srv:
        for k in (0, 2, 5, 8):
            s = streams(srv, f"/api/events?since={k}")
            assert s.next() == {"retry": 2000}
            want = [i for i in all_ids if i > k]
            assert [b["id"] for b in s.events(len(want))] == want
            with pytest.raises(queue.Empty):
                s.next(0.2)

        s = streams(srv, "/api/events?since=1", headers={"Last-Event-ID": "6"})    # the header wins
        assert [b["id"] for b in s.events(2)] == [7, 8]
        with pytest.raises(queue.Empty):
            s.next(0.2)

        s = streams(srv, "/api/events?since=6", headers={"Last-Event-ID": "x"})    # malformed header: ignored
        assert [b["id"] for b in s.events(2)] == [7, 8]

        s = streams(srv, "/api/events?since=-1")
        assert s.status == 400 and json.loads(s.body()) == {"error": "since must be a non-negative integer"}


def test_appended_event_is_delivered_within_one_second(log, streams):
    with serve(log) as srv:
        srv.app.sse_poll = console_api.SSE_POLL_S                           # the real 200 ms poll
        s = streams(srv)
        s.events(len(OPEN))
        t = time.monotonic()
        append(log, rec("transcript_turn", time.time(), "IOPEN", speaker="agent", text="रोलबैक कर दूँ?"))
        (b,) = s.events(1, timeout=2.0)
        assert time.monotonic() - t < 1.0
        assert b["id"] == len(CLOSED) + len(OPEN) + 1 and b["data"]["text"] == "रोलबैक कर दूँ?"


def test_keep_alive_after_idle_interval(log, streams):
    with serve(log, keepalive=0.2) as srv:
        s = streams(srv, "/api/events?since=8")
        assert s.next() == {"retry": 2000}
        assert s.next(1.0) == {"comment": "keep-alive"}
        append(log, rec("call_ended", time.time(), "IOPEN", duration_s=42))
        b = s.next(1.0)
        while "comment" in b:                                               # a keep-alive may race the append
            b = s.next(1.0)
        assert b["id"] == 9 and b["event"] == "call_ended"
        assert s.next(1.0) == {"comment": "keep-alive"}


def test_client_disconnect_does_not_affect_another_client(log, streams):
    with serve(log, keepalive=0.05) as srv:
        a, b = streams(srv, "/api/events?since=8"), streams(srv, "/api/events?since=8")
        assert a.next() == b.next() == {"retry": 2000}
        deadline = time.monotonic() + 2
        while srv.app.sse_clients != 2 and time.monotonic() < deadline:
            time.sleep(0.02)
        assert srv.app.sse_clients == 2
        a.close()

        deadline = time.monotonic() + 3                                     # a's thread notices and ends
        while srv.app.sse_clients != 1 and time.monotonic() < deadline:
            time.sleep(0.02)
        assert srv.app.sse_clients == 1

        append(log, rec("call_ended", time.time(), "IOPEN", duration_s=42))
        (e,) = b.events(1)
        assert e["id"] == 9
        c = streams(srv, "/api/health")                                     # other requests still served
        assert c.status == 200


def test_shutdown_ends_open_streams(log, streams):
    with serve(log) as srv:
        s = streams(srv, "/api/events?since=8")
        assert s.next() == {"retry": 2000}
        srv.shutdown()
        assert s.next(2.0) is None
        deadline = time.monotonic() + 2
        while srv.app.sse_clients and time.monotonic() < deadline:
            time.sleep(0.02)
        assert srv.app.sse_clients == 0
