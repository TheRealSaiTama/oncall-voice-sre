"""Console API: a local, read-only HTTP window onto runs/audit.jsonl (console-api design section 4).

Run with `python -m oncall.console_api`. It binds ONCALL_CONSOLE_BIND, default 127.0.0.1:8770 (Requirement 12.2),
and answers browser requests only for the origins in ONCALL_CONSOLE_ORIGINS (Requirement 12.3). Every route but
two is a GET that reads the audit log or the cluster; none approves, applies or runs an agent fix (Requirement
12.1). The two exceptions are the chaos lab's POST /api/chaos/inject and /api/chaos/reset, which break and reset
the demo shop through oncall.chaos and are refused unless ONCALL_CONSOLE_CHAOS=1 (Requirement 10). Unknown paths get 404 and known paths with another method get 405, both as JSON, and nothing changes
(Requirement 12.5). Every JSON body goes through redact() (Requirement 12.4).

Routes live in ROUTES, a table of path pattern -> {method: handler}. A handler takes (app, request, params) and
returns (status, body), or None when it wrote the response itself (the SSE stream on /api/events does).
"""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlsplit

from .console.events import EventLog
from .console.redact import redact, secret_values
from .console.reducer import IncidentView, open_incident, reduce
from .console.snapshot import build_snapshot

DEFAULT_BIND = "127.0.0.1:8770"
DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"
ALLOW_HEADERS = "Content-Type, Last-Event-ID"
PREFLIGHT_MAX_AGE = 600
MAX_BODY = 64 * 1024
SSE_POLL_S = 0.2                              # tail poll; well inside the 1 s delivery budget (Requirement 3.1)
SSE_KEEPALIVE_S = 15.0                        # comment after this long with nothing sent (Requirement 3.6)
SSE_RETRY_MS = 2000                           # browser reconnect delay, sent once at the start of each stream
SSE_WRITE_TIMEOUT_S = 30.0                    # a client that stops reading is dropped instead of pinning a thread
SSE_BATCH = 256                               # events per write when replaying a long history


# ---- configuration -----------------------------------------------------------------------------
def bind_address(bind: str | tuple | None = None) -> tuple[str, int]:
    """(host, port) from `bind`, else ONCALL_CONSOLE_BIND, else 127.0.0.1:8770. A bare port or ':port' stays on
    loopback, so all interfaces are only ever reached by naming them."""
    if isinstance(bind, tuple):
        return str(bind[0]), int(bind[1])
    raw = (bind if bind is not None else os.environ.get("ONCALL_CONSOLE_BIND") or DEFAULT_BIND).strip()
    host, sep, port = raw.rpartition(":")
    if not sep:
        host, port = "", raw
    return host.strip("[]") or "127.0.0.1", int(port)


def allowed_origins() -> frozenset[str]:
    raw = os.environ.get("ONCALL_CONSOLE_ORIGINS")
    raw = DEFAULT_ORIGINS if raw is None else raw
    return frozenset(o.strip().rstrip("/") for o in raw.split(",") if o.strip())


# ---- shared state ------------------------------------------------------------------------------
class ConsoleApp:
    """One EventLog and one cached reduction shared by every request thread."""

    def __init__(self, log_path: Path, origins: frozenset[str]):
        self.log = EventLog(log_path)
        self.origins = origins
        self._lock = threading.Lock()
        self._key: tuple | None = None
        self._views: dict[str, IncidentView] = {}
        self.sse_poll = SSE_POLL_S            # instance attributes, so tests can shorten them
        self.sse_keepalive = SSE_KEEPALIVE_S
        self.stop = threading.Event()         # set on server shutdown; every open stream ends at its next poll
        self.sse_clients = 0                  # streams currently open
        self.chaos_enabled: bool | None = None  # None: read ONCALL_CONSOLE_CHAOS per request; tests may set a bool
        self.chaos_running: str | None = None   # "inject" or "reset" while one runs; only one at a time
        self.chaos_thread: threading.Thread | None = None

    def _count_stream(self, delta: int) -> None:
        with self._lock:
            self.sse_clients += delta

    def state(self, now: float | None = None) -> tuple[list[dict], dict[str, IncidentView]]:
        """All events and the reducer's views. The views are re-reduced only when the log grew (or was replaced)
        or the clock moved to a new second, which keeps expires_in_s and expiry accurate to one second."""
        now = time.time() if now is None else now
        events = self.log.all()
        key = (len(events), events[-1]["id"] if events else 0, int(now))
        with self._lock:
            if key != self._key:
                self._views = reduce(events, now)
                self._key = key
            return events, self._views


# ---- handlers ----------------------------------------------------------------------------------
def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def get_health(app: ConsoleApp, req, params) -> tuple[int, Any]:
    return 200, {"ok": True}


def get_snapshot(app: ConsoleApp, req, params) -> tuple[int, Any]:
    _, views = app.state()
    return 200, build_snapshot(views, log_errors=app.log.skipped)


def get_incident(app: ConsoleApp, req, params) -> tuple[int, Any]:
    _, views = app.state()
    v = open_incident(views)
    return 200, v.to_dict() if v is not None else None


def get_incidents(app: ConsoleApp, req, params) -> tuple[int, Any]:
    _, views = app.state()
    closed = sorted((v for v in views.values() if v.closed is not None),
                    key=lambda v: v.started if _num(v.started) else float("-inf"), reverse=True)
    return 200, [{"id": v.id, "fault": (v.diagnosis or {}).get("failure_type"), "started": v.started,
                  "outcome": v.outcome,
                  "duration_s": round(v.closed - v.started, 1) if _num(v.closed) and _num(v.started) else None}
                 for v in closed]


def get_incident_by_id(app: ConsoleApp, req, params) -> tuple[int, Any]:
    events, views = app.state()
    iid = params["id"]
    v = views.get(iid)
    if v is None:
        return 404, {"error": "no such incident"}
    return 200, {"incident": v.to_dict(), "events": [e for e in events if e.get("incident") == iid]}


def _event_id(raw) -> int | None:
    """A non-negative integer event id, or None when `raw` is missing or not one."""
    if raw is None:
        return None
    raw = str(raw).strip()
    return int(raw) if raw.isascii() and raw.isdigit() else None


def sse_frames(events: list[dict], secrets: set[str]) -> bytes:
    """`id: <line>\\nevent: <action>\\ndata: <json>\\n\\n` per event, redacted, as UTF-8. json.dumps escapes
    newlines inside strings, so the data is always one line; the event name has CR and LF removed."""
    out = []
    for ev in events:
        ev = redact(ev, secrets)
        name = "".join(c for c in str(ev.get("action") or "message") if c not in "\r\n") or "message"
        data = json.dumps(ev, ensure_ascii=False, default=str)
        out.append(f"id: {ev['id']}\nevent: {name}\ndata: {data}\n\n")
    return "".join(out).encode("utf-8")


def get_events(app: ConsoleApp, req, params) -> tuple[int, Any] | None:
    """SSE stream (Requirement 3). Resume point: Last-Event-ID, else ?since=N, and every event with a larger id
    is sent first (3.3). With neither, the stream starts at the open incident's first event, so the console can
    rebuild the current screen (3.4); the replay is contiguous from there, which keeps a later Last-Event-ID
    resume exact. With no open incident nothing historical is sent. Then it tails the log (3.1)."""
    last = _event_id(req.headers.get("Last-Event-ID"))      # a malformed header is ignored, like a missing one
    if last is None:
        since = parse_qs(urlsplit(req.path).query).get("since")
        if since is not None:
            last = _event_id(since[-1])
            if last is None:
                return 400, {"error": "since must be a non-negative integer"}
    if last is None:
        events, views = app.state()
        v = open_incident(views)
        first = next((e["id"] for e in events if v is not None and e.get("incident") == v.id), None)
        last = first - 1 if first is not None else (events[-1]["id"] if events else 0)
    req.stream_events(last)
    return None


# ---- chaos lab (Requirement 10) ----------------------------------------------------------------
CHAOS_SERVICES = ("web", "orders", "redis")
# Faults whose target chaos.inject fixes whatever service it is given; the others default to orders.
CHAOS_FIXED_SERVICE = {"crashloop_config": "orders", "oomkilled": "orders", "missing_secret": "orders",
                       "dependency_down": "redis"}
CHAOS_MAX_PARAM = 200


def _chaos_enabled(app: ConsoleApp) -> bool:
    return app.chaos_enabled if app.chaos_enabled is not None else os.environ.get("ONCALL_CONSOLE_CHAOS") == "1"


def _chaos_disabled() -> tuple[int, Any]:
    return 403, {"error": "chaos controls are disabled; start the console API with ONCALL_CONSOLE_CHAOS=1"}


def _chaos_busy(app: ConsoleApp) -> tuple[int, Any]:
    return 409, {"error": f"a chaos {app.chaos_running} is still running; wait for it to finish"}


def _run_chaos(app: ConsoleApp, op: str, fn: Callable[[], Any], fields: dict) -> None:
    """Background body of an inject or reset: run it, audit the outcome, then free the slot."""
    from . import audit
    try:
        fn()
        audit.write("console", "chaos_finished", op=op, **fields)
    except (Exception, SystemExit) as e:      # chaos raises SystemExit for an unknown fault, RuntimeError on kubectl
        audit.write("console", "chaos_failed", op=op, error=f"{type(e).__name__}: {str(e)[:300]}", **fields)
    finally:
        with app._lock:
            app.chaos_running = None


def _start_chaos(app: ConsoleApp, op: str, fn: Callable[[], Any], fields: dict) -> tuple[int, Any]:
    """Claim the single chaos slot, audit the request and run `fn` in a thread; 409 when the slot is taken."""
    from . import audit
    with app._lock:
        if app.chaos_running is not None:
            return _chaos_busy(app)
        app.chaos_running = op
    try:
        audit.write("console", "chaos_requested", op=op, **fields)
        t = threading.Thread(target=_run_chaos, args=(app, op, fn, fields), name=f"chaos-{op}", daemon=True)
        app.chaos_thread = t
        t.start()
    except BaseException:
        with app._lock:
            app.chaos_running = None
        raise
    return 202, {"accepted": True, "action": op, **fields}


def get_chaos(app: ConsoleApp, req, params) -> tuple[int, Any]:
    from . import chaos
    return 200, {"enabled": _chaos_enabled(app), "running": app.chaos_running,
                 "faults": [{"fault": f, "default_service": CHAOS_FIXED_SERVICE.get(f, "orders")}
                            for f in chaos.FAULTS],
                 "services": list(CHAOS_SERVICES)}


def post_chaos_inject(app: ConsoleApp, req, params) -> tuple[int, Any]:
    """Inject one fault (Requirements 10.2 to 10.6). Every refusal returns before the injector is touched."""
    if not _chaos_enabled(app):
        return _chaos_disabled()
    try:
        body = json.loads((req.request_body or b"").decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return 400, {"error": "body must be a JSON object"}
    if not isinstance(body, dict):
        return 400, {"error": "body must be a JSON object"}
    from . import chaos
    fault, service, param = body.get("fault"), body.get("service"), body.get("param")
    if not isinstance(fault, str) or fault not in chaos.FAULTS:
        return 400, {"error": f"unknown fault; expected one of {', '.join(chaos.FAULTS)}"}
    if service is not None and (not isinstance(service, str) or service not in CHAOS_SERVICES):
        return 400, {"error": f"unknown service; expected one of {', '.join(CHAOS_SERVICES)}"}
    if param is not None and (not isinstance(param, str) or not param or len(param) > CHAOS_MAX_PARAM
                              or not param.isprintable()):
        return 400, {"error": f"param must be a printable string of at most {CHAOS_MAX_PARAM} characters"}
    service = CHAOS_FIXED_SERVICE.get(fault) or service or "orders"
    _, views = app.state()
    if (v := open_incident(views)) is not None:
        return 409, {"error": f"incident {v.id} is open; close it before injecting another fault"}
    return _start_chaos(app, "inject", lambda: chaos.inject(fault, service, param),
                        {"fault": fault, "service": service, "param": param})


def post_chaos_reset(app: ConsoleApp, req, params) -> tuple[int, Any]:
    if not _chaos_enabled(app):
        return _chaos_disabled()
    from . import chaos
    return _start_chaos(app, "reset", lambda: chaos.reset(), {"fault": None, "service": None})


ROUTES: dict[str, dict[str, Callable]] = {
    "/api/health": {"GET": get_health},
    "/api/snapshot": {"GET": get_snapshot},
    "/api/incident": {"GET": get_incident},
    "/api/incidents": {"GET": get_incidents},
    "/api/incidents/{id}": {"GET": get_incident_by_id},
    "/api/events": {"GET": get_events},
    "/api/chaos": {"GET": get_chaos},
    "/api/chaos/inject": {"POST": post_chaos_inject},
    "/api/chaos/reset": {"POST": post_chaos_reset},
}


def match(path: str) -> tuple[dict[str, Callable], dict[str, str]] | None:
    """The ROUTES entry for `path` and its {name} parameters, or None."""
    segs = path.strip("/").split("/")
    for pattern, methods in ROUTES.items():
        psegs = pattern.strip("/").split("/")
        if len(psegs) != len(segs):
            continue
        params: dict[str, str] = {}
        for p, s in zip(psegs, segs):
            if p.startswith("{") and p.endswith("}"):
                if not s:
                    break
                params[p[1:-1]] = unquote(s)
            elif p != s:
                break
        else:
            return methods, params
    return None


# ---- HTTP plumbing -----------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "oncall-console"
    sys_version = ""

    def __getattr__(self, name: str):
        # BaseHTTPRequestHandler looks up do_<METHOD>; send every method, known or not, through the router so
        # that unexpected ones get a JSON 404/405 instead of a 501 HTML page.
        if name.startswith("do_"):
            return self._dispatch
        raise AttributeError(name)

    @property
    def app(self) -> ConsoleApp:
        return self.server.app

    def _read_body(self) -> bytes | None:
        """The request body (Content-Length only), or None when it is malformed or larger than MAX_BODY. Read
        before any response, so an unread body never turns the connection close into a reset."""
        raw = self.headers.get("Content-Length")
        try:
            n = int(raw) if raw else 0
        except ValueError:
            return None
        if n < 0 or n > MAX_BODY:
            return None
        return self.rfile.read(n) if n else b""

    def _dispatch(self) -> None:
        method = self.command.upper()
        path = urlsplit(self.path).path
        self.request_body = self._read_body()
        if self.request_body is None:
            self.close_connection = True
            return self.send_json(413, {"error": "request body too large or malformed"})
        m = match(path)
        if m is None:
            return self.send_json(404, {"error": "not found"})
        methods, params = m
        if method == "OPTIONS":
            return self._preflight(methods)
        handler = methods.get(method)
        if handler is None:
            return self.send_json(405, {"error": "method not allowed"},
                                  {"Allow": ", ".join(sorted(methods) + ["OPTIONS"])})
        try:
            result = handler(self.app, self, params)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as e:                # never echo exception text: it could hold anything
            self.log_error("handler %s failed: %s", path, type(e).__name__)
            return self.send_json(500, {"error": "internal error"})
        if result is not None:
            self.send_json(*result)

    def _preflight(self, methods: dict) -> None:
        if self._origin() is None:
            return self.send_json(403, {"error": "origin not allowed"})
        self.send_response(204)
        self._cors()
        self.send_header("Access-Control-Allow-Methods", ", ".join(sorted(methods) + ["OPTIONS"]))
        self.send_header("Access-Control-Allow-Headers", ALLOW_HEADERS)
        self.send_header("Access-Control-Max-Age", str(PREFLIGHT_MAX_AGE))
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _origin(self) -> str | None:
        """The request's Origin when it is on the allowlist, else None."""
        o = (self.headers.get("Origin") or "").strip().rstrip("/")
        return o if o and o in self.app.origins else None

    def _cors(self) -> None:
        o = self._origin()
        if o is not None:
            self.send_header("Access-Control-Allow-Origin", o)
        self.send_header("Vary", "Origin")

    def send_json(self, status: int, obj: Any, headers: dict[str, str] | None = None) -> None:
        body = json.dumps(redact(obj, secret_values()), ensure_ascii=False, default=str).encode("utf-8")
        try:
            self.send_response(status)
            self._cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def stream_events(self, last: int) -> None:
        """Write the SSE response: every event after `last`, then new ones as the log grows, polled every
        app.sse_poll seconds, with a keep-alive comment after app.sse_keepalive seconds of silence. Ends when
        the client goes away (any socket error) or the server shuts down; other connections are unaffected."""
        app = self.app
        self.close_connection = True          # HTTP/1.0 stream: the body ends when the connection closes
        try:
            self.connection.settimeout(SSE_WRITE_TIMEOUT_S)
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(f"retry: {SSE_RETRY_MS}\n\n".encode("ascii"))
        except OSError:
            return
        app._count_stream(1)
        try:
            quiet_since = time.monotonic()
            while not app.stop.is_set():
                events = app.log.since(last)
                if events:
                    secrets = secret_values()
                    for i in range(0, len(events), SSE_BATCH):
                        self.wfile.write(sse_frames(events[i:i + SSE_BATCH], secrets))
                    last = events[-1]["id"]
                    quiet_since = time.monotonic()
                elif time.monotonic() - quiet_since >= app.sse_keepalive:
                    self.wfile.write(b": keep-alive\n\n")
                    quiet_since = time.monotonic()
                if app.stop.wait(app.sse_poll):
                    break
        except OSError:                       # broken pipe, reset, abort (WinError 10053/10054), write timeout
            pass
        finally:
            app._count_stream(-1)

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """Malformed requests (bad request line, header too long) also get JSON, never an HTML page."""
        self.close_connection = True
        body = json.dumps({"error": self.responses.get(code, ("error",))[0].lower()}).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if getattr(self, "command", None) != "HEAD" and code >= 200 and code not in (204, 304):
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass


class _Server(ThreadingHTTPServer):
    """Shutting down also tells open SSE streams to end, so their threads don't outlive the server."""
    daemon_threads = True

    def _stop_streams(self) -> None:
        app = getattr(self, "app", None)      # absent when bind fails inside __init__
        if app is not None:
            app.stop.set()

    def shutdown(self) -> None:
        self._stop_streams()
        super().shutdown()

    def server_close(self) -> None:
        self._stop_streams()
        super().server_close()


class _Server6(_Server):
    address_family = socket.AF_INET6


def make_server(bind: str | tuple | None = None, log_path: Path | str | None = None) -> ThreadingHTTPServer:
    """A bound, not yet serving, Console API server. Port 0 picks a free port (see server.server_address)."""
    host, port = bind_address(bind)
    if log_path is None:
        from . import audit                   # read at call time, so a patched audit.LOG is honoured
        log_path = audit.LOG
    cls = _Server6 if ":" in host else _Server
    srv = cls((host, port), Handler)
    srv.app = ConsoleApp(Path(log_path), allowed_origins())
    return srv


def main() -> None:
    srv = make_server()
    host, port = srv.server_address[:2]
    print(f"console api on http://{host}:{port}  log={srv.app.log.path}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    sys.exit(main())
