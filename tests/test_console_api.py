"""Console API HTTP layer (console-api Requirements 11, 12): a real server on a free loopback port, a hand-written
temporary audit log, and kubectl faked so nothing reaches the cluster."""
import json
import secrets
import threading
import time
import urllib.error
import urllib.request

import pytest

from oncall import console_api, kube
from oncall.console import redact as redact_mod
from oncall.console import snapshot

KEYS = ("SIE_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "SARVAM_API_KEY")
T0 = time.time() - 10_000
ALLOWED = "http://localhost:3000"


def incident(iid, start, outcome=None, extra=()):
    evs = [("alert_fired", 0.0, {"deployment": "orders"}),
           ("call_started", 1.0, {"transport": "webrtc"}),
           ("diagnosis", 10.2, {"diagnosis": "D" + iid, "failure_type": "oomkilled", "unsure": False,
                                "model": "fastino/GLiNER2.5-Decide"}),
           ("proposal", 11.0, {"proposal": "P" + iid, "created": start + 11, "expires": start + 611}),
           ("consent_changed", 12.0, {"proposal": "P" + iid, "state": "approved", "words": "haan"}),
           ("apply", 13.0, {"proposal": "P" + iid, "ok": True}),
           ("verify", 60.0, {"proposal": "P" + iid, "healthy": True, "checks": {"rollout_complete": True}})]
    evs += list(extra)
    if outcome:
        evs.append(("incident_closed", 61.0, {"outcome": outcome}))
    return [{"t": start + dt, "id": secrets.token_hex(4), "actor": "agent", "action": a, "incident": iid, **f}
            for a, dt, f in evs]


@pytest.fixture
def keys(monkeypatch):
    vals = {k: secrets.token_hex(12) for k in KEYS}
    for k, v in vals.items():
        monkeypatch.setenv(k, v)
    return vals


@pytest.fixture
def api(tmp_path, monkeypatch, keys):
    monkeypatch.setattr(redact_mod, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(snapshot, "RESULTS_DIR", tmp_path / "results")
    monkeypatch.delenv("ONCALL_CONSOLE_ORIGINS", raising=False)
    deps = [{"metadata": {"name": "orders"},
             "spec": {"replicas": 1, "selector": {"matchLabels": {"app": "orders"}},
                      "template": {"spec": {"containers": [{"image": f"repo/{keys['SIE_API_KEY']}:1"}]}}},
             "status": {"readyReplicas": 1}}]
    pods = [{"metadata": {"name": "orders-a", "labels": {"app": "orders"}},
             "status": {"containerStatuses": [{"ready": True, "restartCount": 0}]}}]
    monkeypatch.setattr(kube, "deployments", lambda: deps)
    monkeypatch.setattr(kube, "pods", lambda app=None: pods)

    events = incident("I1", T0, "recovered") + incident("I2", T0 + 1000, "declined")
    events.insert(3, {"t": T0 + 5, "actor": "agent", "action": "tool_call", "tool": "get_pods"})   # no incident
    turn = ("transcript_turn", 70.0, {"speaker": "engineer", "t_end": T0 + 5070,
                                      "text": f"orders नीचे है, key {keys['GROQ_API_KEY']}"})
    events += incident("IOPEN", T0 + 5000, extra=[turn])
    log = tmp_path / "audit.jsonl"
    log.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in events), encoding="utf-8")

    srv = console_api.make_server("127.0.0.1:0", log)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    host, port = srv.server_address[:2]
    yield {"url": f"http://{host}:{port}", "log": log, "srv": srv}
    srv.shutdown()
    srv.server_close()


def call(base, path, method="GET", headers=None, data=None):
    req = urllib.request.Request(base + path, method=method, headers=headers or {}, data=data)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.headers, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        with e:
            return e.code, e.headers, e.read().decode("utf-8")


def get_json(base, path, **kw):
    status, headers, body = call(base, path, **kw)
    return status, headers, json.loads(body) if body else None


def test_get_routes(api):
    u = api["url"]
    assert get_json(u, "/api/health")[::2] == (200, {"ok": True})

    status, h, snap = get_json(u, "/api/snapshot")
    assert status == 200 and h["Content-Type"].startswith("application/json")
    assert snap["cluster_ok"] is True and [s["name"] for s in snap["services"]] == ["orders"]
    assert [r["id"] for r in snap["recent_incidents"]] == ["I2", "I1"]
    assert snap["open_incident"]["id"] == "IOPEN" and snap["log_errors"] == 0

    status, _, view = get_json(u, "/api/incident")
    assert status == 200 and view["id"] == "IOPEN" and view["stage"] == "recovered"
    assert view["diagnosis"]["model"] == "fastino/GLiNER2.5-Decide"
    assert view["transcript"][0]["text"] == "***"                           # the turn held a key
    assert view["closed"] is None

    status, _, rows = get_json(u, "/api/incidents")
    assert status == 200
    assert rows == [{"id": "I2", "fault": "oomkilled", "started": T0 + 1000, "outcome": "declined", "duration_s": 61.0},
                    {"id": "I1", "fault": "oomkilled", "started": T0, "outcome": "recovered", "duration_s": 61.0}]

    status, _, one = get_json(u, "/api/incidents/I1")
    assert status == 200 and one["incident"]["id"] == "I1" and one["incident"]["outcome"] == "recovered"
    ids = [e["id"] for e in one["events"]]
    assert ids == sorted(ids) and len(ids) == 8 and 4 not in ids             # line 4 is the untagged tool call
    assert {e["incident"] for e in one["events"]} == {"I1"}
    assert one["events"][0]["action"] == "alert_fired" and one["events"][-1]["action"] == "incident_closed"

    assert get_json(u, "/api/incidents/NOPE")[::2] == (404, {"error": "no such incident"})


def test_unknown_paths_and_methods_are_json_errors_and_change_nothing(api):
    u, log = api["url"], api["log"]
    before = log.read_bytes()
    for path in ("/", "/api", "/api/nope", "/api/incidents/I1/events", "/api/approve", "/api/apply"):
        status, h, body = get_json(u, path)
        assert status == 404 and body == {"error": "not found"} and h["Content-Type"].startswith("application/json")
    for method, path in (("POST", "/api/snapshot"), ("DELETE", "/api/incidents/I1"), ("PUT", "/api/incident"),
                         ("PATCH", "/api/health"), ("FOO", "/api/snapshot")):
        status, h, body = get_json(u, path, method=method, data=b"{}" if method != "FOO" else None)
        assert status == 405 and body == {"error": "method not allowed"} and "GET" in h["Allow"]
    assert get_json(u, "/api/approve", method="POST", data=b"{}")[0] == 404
    assert log.read_bytes() == before


def test_cors_only_for_allowed_origins(api):
    u = api["url"]
    _, h, _ = call(u, "/api/health", headers={"Origin": ALLOWED})
    assert h["Access-Control-Allow-Origin"] == ALLOWED and h["Vary"] == "Origin"
    _, h, _ = call(u, "/api/health", headers={"Origin": "http://127.0.0.1:3000"})
    assert h["Access-Control-Allow-Origin"] == "http://127.0.0.1:3000"
    for origin in ("http://evil.example", "null", "http://localhost:3001"):
        _, h, _ = call(u, "/api/snapshot", headers={"Origin": origin})
        assert "Access-Control-Allow-Origin" not in h and h["Vary"] == "Origin"
    _, h, _ = call(u, "/api/health")
    assert "Access-Control-Allow-Origin" not in h

    status, h, body = call(u, "/api/incidents/I1", method="OPTIONS",
                           headers={"Origin": ALLOWED, "Access-Control-Request-Method": "GET"})
    assert status == 204 and body == "" and h["Access-Control-Allow-Origin"] == ALLOWED
    assert "GET" in h["Access-Control-Allow-Methods"] and "Last-Event-ID" in h["Access-Control-Allow-Headers"]
    status, h, _ = call(u, "/api/health", method="OPTIONS", headers={"Origin": "http://evil.example"})
    assert status == 403 and "Access-Control-Allow-Origin" not in h
    assert call(u, "/api/nope", method="OPTIONS", headers={"Origin": ALLOWED})[0] == 404


def test_origins_from_env(monkeypatch):
    monkeypatch.setenv("ONCALL_CONSOLE_ORIGINS", " http://a.test:3000/ ,,http://b.test ")
    assert console_api.allowed_origins() == {"http://a.test:3000", "http://b.test"}
    monkeypatch.delenv("ONCALL_CONSOLE_ORIGINS")
    assert console_api.allowed_origins() == {"http://localhost:3000", "http://127.0.0.1:3000"}


def test_no_secret_in_any_response(api, keys):
    u = api["url"]
    for path in ("/api/health", "/api/snapshot", "/api/incident", "/api/incidents", "/api/incidents/IOPEN",
                 "/api/incidents/I1", "/api/incidents/NOPE", "/api/nope"):
        _, h, body = call(u, path, headers={"Origin": ALLOWED})
        text = body + "".join(f"{k}: {v}\n" for k, v in h.items())
        for v in keys.values():
            assert v not in text, path


def test_route_table_is_read_only():
    forbidden = ("approve", "apply", "kubectl", "patch", "exec", "consent")
    writes = {"/api/chaos/inject", "/api/chaos/reset"}                       # the gated chaos lab, nothing else
    for pattern, methods in console_api.ROUTES.items():
        assert not any(w in pattern.lower() for w in forbidden), pattern
        assert set(methods) == ({"POST"} if pattern in writes else {"GET"}), pattern


def test_default_bind_is_loopback(monkeypatch):
    monkeypatch.delenv("ONCALL_CONSOLE_BIND", raising=False)
    assert console_api.DEFAULT_BIND == "127.0.0.1:8770"
    assert console_api.bind_address() == ("127.0.0.1", 8770)
    assert console_api.bind_address(":9000") == ("127.0.0.1", 9000)
    assert console_api.bind_address("9001") == ("127.0.0.1", 9001)
    monkeypatch.setenv("ONCALL_CONSOLE_BIND", "0.0.0.0:8771")
    assert console_api.bind_address() == ("0.0.0.0", 8771)


def test_reduction_is_cached_until_the_log_grows(tmp_path):
    log = tmp_path / "audit.jsonl"
    log.write_text("".join(json.dumps(e) + "\n" for e in incident("I1", T0, "recovered")), encoding="utf-8")
    app = console_api.ConsoleApp(log, frozenset())
    now = time.time()
    _, v1 = app.state(now)
    assert app.state(now)[1] is v1
    assert console_api.get_incident(app, None, {}) == (200, None)            # only a closed incident
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": now, "actor": "agent", "action": "alert_fired", "incident": "I9"}) + "\n")
    _, v2 = app.state(now)
    assert v2 is not v1 and set(v2) == {"I1", "I9"}
    status, view = console_api.get_incident(app, None, {})
    assert status == 200 and view["id"] == "I9" and view["stage"] == "incoming-call"
