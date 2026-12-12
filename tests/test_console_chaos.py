"""Console chaos routes (console-api Requirement 10): a real server on a free loopback port, a temporary audit
log, and oncall.chaos.inject/reset replaced by recorders, so nothing reaches the cluster."""
import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from oncall import audit, chaos, console_api, incident


class FakeChaos:
    """Records inject/reset calls. While `gate` is clear, calls block, which keeps the chaos slot busy."""

    def __init__(self):
        self.calls = []
        self.gate = threading.Event()
        self.gate.set()
        self.started = threading.Event()

    def inject(self, fault, service="orders", param=None):
        self.calls.append(("inject", fault, service, param))
        self.started.set()
        self.gate.wait(5)
        return {"fault": fault, "service": service, "param": param}

    def reset(self):
        self.calls.append(("reset",))
        self.started.set()
        self.gate.wait(5)


@pytest.fixture
def lab(tmp_path, monkeypatch):
    log = tmp_path / "audit.jsonl"
    log.write_text("", encoding="utf-8")
    monkeypatch.setattr(audit, "LOG", log)
    incident._reset()
    fake = FakeChaos()
    monkeypatch.setattr(chaos, "inject", fake.inject)
    monkeypatch.setattr(chaos, "reset", fake.reset)
    monkeypatch.setenv("ONCALL_CONSOLE_CHAOS", "1")
    srv = console_api.make_server("127.0.0.1:0", log)
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    host, port = srv.server_address[:2]
    yield {"url": f"http://{host}:{port}", "log": log, "app": srv.app, "fake": fake}
    fake.gate.set()
    if srv.app.chaos_thread is not None:
        srv.app.chaos_thread.join(5)
    srv.shutdown()
    srv.server_close()


def post(base, path, body=None, raw=None):
    data = raw if raw is not None else json.dumps(body if body is not None else {}).encode("utf-8")
    req = urllib.request.Request(base + path, method="POST", data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        with e:
            return e.code, json.loads(e.read())


def rows(log):
    return [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]


def finish(lab):
    lab["app"].chaos_thread.join(5)
    assert lab["app"].chaos_running is None


def test_scenarios_list_faults_with_default_service(lab):
    with urllib.request.urlopen(lab["url"] + "/api/chaos", timeout=5) as r:
        body = json.loads(r.read())
    assert body["enabled"] is True and body["services"] == ["web", "orders", "redis"]
    assert [f["fault"] for f in body["faults"]] == chaos.FAULTS
    defaults = {f["fault"]: f["default_service"] for f in body["faults"]}
    assert defaults["dependency_down"] == "redis"
    assert {s for f, s in defaults.items() if f != "dependency_down"} == {"orders"}


def test_disabled_refuses_inject_and_reset(lab, monkeypatch):
    monkeypatch.delenv("ONCALL_CONSOLE_CHAOS")
    for path in ("/api/chaos/inject", "/api/chaos/reset"):
        status, body = post(lab["url"], path, {"fault": "oomkilled"})
        assert status == 403 and "ONCALL_CONSOLE_CHAOS" in body["error"]
    lab["app"].chaos_enabled = False                                        # the app attribute overrides the env
    monkeypatch.setenv("ONCALL_CONSOLE_CHAOS", "1")
    assert post(lab["url"], "/api/chaos/inject", {"fault": "oomkilled"})[0] == 403
    assert lab["fake"].calls == [] and rows(lab["log"]) == []


@pytest.mark.parametrize("body,raw", [({"fault": "rm_rf"}, None), ({}, None), ({"fault": "bad_image", "service": "db"}, None),
                                      ({"fault": "bad_image", "param": 7}, None), (None, b"not json"), (None, b"[1]")])
def test_bad_requests_are_refused(lab, body, raw):
    status, resp = post(lab["url"], "/api/chaos/inject", body, raw)
    assert status == 400 and resp["error"]
    assert lab["fake"].calls == [] and rows(lab["log"]) == [] and lab["app"].chaos_running is None


def test_open_incident_refuses_inject(lab):
    with lab["log"].open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.time(), "actor": "alertmanager", "action": "alert_fired", "incident": "I1"}) + "\n")
    status, body = post(lab["url"], "/api/chaos/inject", {"fault": "oomkilled"})
    assert status == 409 and "I1" in body["error"]
    assert lab["fake"].calls == [] and [r["action"] for r in rows(lab["log"])] == ["alert_fired"]


def test_inject_runs_in_background_and_is_audited(lab):
    status, body = post(lab["url"], "/api/chaos/inject", {"fault": "bad_image", "service": "web", "param": "nginx:x"})
    assert status == 202
    assert body == {"accepted": True, "action": "inject", "fault": "bad_image", "service": "web", "param": "nginx:x"}
    finish(lab)
    assert lab["fake"].calls == [("inject", "bad_image", "web", "nginx:x")]
    log = rows(lab["log"])
    assert [(r["actor"], r["action"], r["op"]) for r in log] == [("console", "chaos_requested", "inject"),
                                                                 ("console", "chaos_finished", "inject")]
    assert log[0]["fault"] == "bad_image" and log[0]["service"] == "web"


def test_fixed_target_faults_use_their_service(lab):
    assert post(lab["url"], "/api/chaos/inject", {"fault": "dependency_down", "service": "web"})[1]["service"] == "redis"
    finish(lab)
    assert post(lab["url"], "/api/chaos/inject", {"fault": "bad_probe"})[1]["service"] == "orders"
    finish(lab)
    assert lab["fake"].calls == [("inject", "dependency_down", "redis", None), ("inject", "bad_probe", "orders", None)]


def test_reset_is_audited_and_failures_are_recorded(lab, monkeypatch):
    assert post(lab["url"], "/api/chaos/reset")[0] == 202
    finish(lab)
    assert lab["fake"].calls == [("reset",)]

    def broken():
        raise RuntimeError("kubectl rollout status failed")
    monkeypatch.setattr(chaos, "reset", broken)
    assert post(lab["url"], "/api/chaos/reset")[0] == 202
    finish(lab)
    actions = [(r["actor"], r["action"]) for r in rows(lab["log"])]
    assert actions == [("console", "chaos_requested"), ("console", "chaos_finished"),
                       ("console", "chaos_requested"), ("console", "chaos_failed")]
    assert "RuntimeError" in rows(lab["log"])[-1]["error"]


def test_second_action_while_one_runs_is_refused(lab):
    fake = lab["fake"]
    fake.gate.clear()
    assert post(lab["url"], "/api/chaos/inject", {"fault": "oomkilled"})[0] == 202
    assert fake.started.wait(5)
    for path, body in (("/api/chaos/inject", {"fault": "bad_probe"}), ("/api/chaos/reset", {})):
        status, resp = post(lab["url"], path, body)
        assert status == 409 and "inject" in resp["error"]
    fake.gate.set()
    finish(lab)
    assert fake.calls == [("inject", "oomkilled", "orders", None)]
    assert post(lab["url"], "/api/chaos/reset")[0] == 202                    # the slot is free again
    finish(lab)
