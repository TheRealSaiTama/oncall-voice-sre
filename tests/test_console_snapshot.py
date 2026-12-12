"""Console snapshot (console-api Requirement 1, 12.4): kubectl and files are faked, nothing touches the cluster."""
import json
import secrets

import pytest

from oncall import kube
from oncall.console import redact as redact_mod
from oncall.console import snapshot
from oncall.console.reducer import reduce
from oncall.console.redact import redact

T0 = 1_796_540_000.0
KEYS = ("SIE_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "SARVAM_API_KEY")


@pytest.fixture(autouse=True)
def _files(tmp_path, monkeypatch):
    monkeypatch.setattr(redact_mod, "ENV_FILE", tmp_path / ".env")          # not the real .env
    monkeypatch.setattr(snapshot, "RESULTS_DIR", tmp_path / "results")      # empty unless a test fills it
    monkeypatch.delenv("ONCALL_CONSOLE_CHAOS", raising=False)


def dep(name, desired, ready, image="python:3.12-slim"):
    st = {"readyReplicas": ready} if ready else {}                          # kubectl omits readyReplicas at 0
    return {"metadata": {"name": name},
            "spec": {"replicas": desired, "selector": {"matchLabels": {"app": name}},
                     "template": {"spec": {"containers": [{"name": name, "image": image}]}}},
            "status": st}


def pod(name, app, ready=True, restarts=0, terminating=False):
    meta = {"name": name, "labels": {"app": app}}
    if terminating:
        meta["deletionTimestamp"] = "2026-12-06T10:00:00Z"
    return {"metadata": meta, "status": {"containerStatuses": [{"ready": ready, "restartCount": restarts}]}}


def fake_cluster(monkeypatch, deps, pods):
    monkeypatch.setattr(kube, "deployments", lambda: deps)
    monkeypatch.setattr(kube, "pods", lambda app=None: pods)


def no_cluster(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("Unable to connect to the server")
    monkeypatch.setattr(kube, "deployments", boom)
    monkeypatch.setattr(kube, "pods", boom)


def incident_events(iid, start, eid0, fault="oomkilled", outcome="recovered", closed=True):
    evs = [("alert_fired", 0.0, {"deployment": "orders"}),
           ("diagnosis", 10.2, {"diagnosis": "D" + iid, "failure_type": fault, "unsure": False}),
           ("proposal", 11.0, {"proposal": "P" + iid, "created": start + 11, "expires": start + 611}),
           ("consent_changed", 12.0, {"proposal": "P" + iid, "state": "approved"}),
           ("apply", 13.0, {"proposal": "P" + iid, "ok": True}),
           ("verify", 60.0, {"proposal": "P" + iid, "healthy": True,
                             "checks": {"rollout_complete": True, "pods_ready": True, "restarts_flat": True, "slo": True},
                             "slo": {"requests": 20, "success": 1.0, "p95_ms": 40.0, "pass": True}})]
    if closed:
        evs.append(("incident_closed", 61.0, {"outcome": outcome}))
    return [{"id": eid0 + i, "t": start + dt, "actor": "agent", "action": a, "incident": iid, **f}
            for i, (a, dt, f) in enumerate(evs)]


def test_services_and_health_rules(monkeypatch):
    fake_cluster(monkeypatch,
                 [dep("web", 2, 2), dep("orders", 2, 1), dep("redis", 1, 0), dep("cache", 0, 0)],
                 [pod("web-a", "web"), pod("web-b", "web", restarts=1),
                  pod("orders-a", "orders", restarts=3), pod("orders-b", "orders", ready=False),
                  pod("orders-old", "orders", terminating=True),
                  pod("redis-a", "redis", ready=False, restarts=5)])
    snap = snapshot.build_snapshot({})
    assert snap["cluster_ok"] is True and snap["namespace"]
    by = {s["name"]: s for s in snap["services"]}
    assert [s["name"] for s in snap["services"]] == ["web", "orders", "redis", "cache"]
    assert {n: s["health"] for n, s in by.items()} == {"web": "healthy", "orders": "degraded", "redis": "down",
                                                       "cache": "down"}
    assert by["web"]["image"] == "python:3.12-slim" and (by["web"]["desired"], by["web"]["ready"]) == (2, 2)
    assert by["orders"]["pods"] == [{"name": "orders-a", "ready": True, "restarts": 3},
                                    {"name": "orders-b", "ready": False, "restarts": 0}]   # terminating pod skipped
    assert by["cache"]["pods"] == []
    assert snapshot.health(3, 3) == "healthy" and snapshot.health(3, 2) == "degraded"
    assert snapshot.health(0, 0) == "down" and snapshot.health(1, 0) == "down"


def test_cluster_unreachable_still_returns_snapshot(monkeypatch):
    no_cluster(monkeypatch)
    views = reduce(incident_events("I1", T0, 1), now=T0 + 100)
    snap = snapshot.build_snapshot(views, log_errors=2)
    assert snap["cluster_ok"] is False and snap["services"] == []
    assert snap["log_errors"] == 2 and len(snap["recent_incidents"]) == 1 and snap["models"]
    json.dumps(snap)


def test_keys_are_set_or_missing_and_values_never_leak(monkeypatch, tmp_path):
    vals = {k: secrets.token_hex(12) for k in KEYS}
    for k, v in vals.items():
        monkeypatch.setenv(k, v)
    other = secrets.token_urlsafe(16)                                       # a non-key value that is only in .env
    (tmp_path / ".env").write_text(f"SOME_TOKEN={other}\nSHORT=abc\n", encoding="utf-8")
    leaky = list(vals.values()) + [other]
    # Smuggle the values into everything the snapshot reads: kubectl data, the doctor file and the audit log.
    fake_cluster(monkeypatch, [dep("web", 1, 1, image=f"repo/{vals['SIE_API_KEY']}:1")],
                 [pod(f"web-{vals['GROQ_API_KEY']}", "web")])
    snapshot.DOCTOR_FILE.write_text(json.dumps({"models": {"classify": {"ok": False, "ms": 9, "probed_at": 1,
                                                                         "error": f"bad key {vals['SARVAM_API_KEY']}"}}}),
                                    encoding="utf-8")
    evs = incident_events("I1", T0, 1, closed=False)
    evs.append({"id": 99, "t": T0 + 70, "actor": "engineer", "action": "transcript_turn", "incident": "I1",
                "speaker": "engineer", "text": f"key is {vals['GEMINI_API_KEY']} and {other}", "t_end": T0 + 70})
    snap = snapshot.build_snapshot(reduce(evs, now=T0 + 100))
    text = json.dumps(snap, ensure_ascii=False)
    assert snap["keys"] == {k: "SET" for k in KEYS}
    for v in leaky:
        assert v not in text
    assert snap["services"][0]["image"] == "***" and snap["services"][0]["name"] == "web"   # short values kept

    for k in KEYS:
        monkeypatch.delenv(k)
    assert snapshot.build_snapshot({})["keys"] == {k: "MISSING" for k in KEYS}


def test_redact_masks_equal_and_containing_strings_including_keys(tmp_path):
    s = "s3cr3t-value-123"
    got = redact({"a": s, "b": [f"x {s} y", ("ok", 5)], f"k{s}": None, "c": "short", "n": 1.5}, {s})
    assert got == {"a": "***", "b": ["***", ["ok", 5]], "***": None, "c": "short", "n": 1.5}
    assert redact({"a": "abc"}, set()) == {"a": "abc"}


def test_only_secret_named_env_values_are_secrets(monkeypatch, tmp_path):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)
    (tmp_path / ".env").write_text("GROQ_MODEL=llama-3.3-70b-versatile\nSARVAM_VOICE=anushka-voice\n"
                                   "TWILIO_AUTH_TOKEN=tok-1234567890\nDB_PASSWORD=hunter2hunter2\n"
                                   "my_secret=lowercase-secret\nAPI_KEY=short\n", encoding="utf-8")
    assert redact_mod.secret_values() == {"tok-1234567890", "hunter2hunter2", "lowercase-secret"}
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-env-only-value")
    assert "gemini-env-only-value" in redact_mod.secret_values()
    got = redact({"model": "llama-3.3-70b-versatile", "voice": "anushka-voice", "t": "x tok-1234567890"})
    assert got == {"model": "llama-3.3-70b-versatile", "voice": "anushka-voice", "t": "***"}


def test_newest_eval_file_per_mode_by_numeric_timestamp(monkeypatch):
    no_cluster(monkeypatch)
    d = snapshot.RESULTS_DIR
    d.mkdir()

    def write(name, **summary):
        (d / name).write_text(json.dumps({"summary": summary, "rows": []}), encoding="utf-8")

    write("sie-test-99.json", mode="sie", split="test", n=30, correct=20, unsure=1, confident_wrong=9, median_s=1.0)
    write("sie-test-100.json", mode="sie", split="test", n=30, correct=27, unsure=3, confident_wrong=0, median_s=0.36)
    write("sie-dev-999.json", mode="sie", split="dev", n=10, correct=1, unsure=0, confident_wrong=9, median_s=9.0)
    write("rules-test-5.json", mode="rules", split="test", n=30, correct=15, unsure=0, confident_wrong=15,
          median_s=0.01)
    (d / "retrieval-20.json").write_text(json.dumps({"used_sie": True, "total": {"n": 24, "sie": 24},
                                                     "by_lang": {"hi": {"n": 6}}, "rows": []}), encoding="utf-8")
    (d / "retrieval-3.json").write_text(json.dumps({"total": {"n": 1}}), encoding="utf-8")

    snap = snapshot.build_snapshot({})
    assert snap["eval"] == [
        {"mode": "rules", "split": "test", "n": 30, "correct": 15, "unsure": 0, "confident_wrong": 15,
         "median_s": 0.01, "file": "rules-test-5.json"},
        {"mode": "sie", "split": "test", "n": 30, "correct": 27, "unsure": 3, "confident_wrong": 0,
         "median_s": 0.36, "file": "sie-test-100.json"}]
    assert snap["retrieval"] == {"file": "retrieval-20.json", "used_sie": True, "total": {"n": 24, "sie": 24},
                                 "by_lang": {"hi": {"n": 6}}}


def test_missing_eval_dir_gives_empty_list(monkeypatch):
    no_cluster(monkeypatch)
    snap = snapshot.build_snapshot({})
    assert snap["eval"] == [] and snap["retrieval"] is None


def test_recent_incidents_bounded_to_ten_newest_first_and_open_incident(monkeypatch):
    no_cluster(monkeypatch)
    evs, eid = [], 1
    order = [3, 11, 0, 7, 1, 10, 5, 2, 9, 4, 8, 6]                          # closed incidents, shuffled start times
    for i in order:
        batch = incident_events(f"I{i:02d}", T0 + i * 1000, eid, outcome="recovered" if i % 2 else "declined")
        evs += batch
        eid += len(batch)
    evs += incident_events("IOPEN", T0 + 50_000, eid, closed=False)
    snap = snapshot.build_snapshot(reduce(evs, now=T0 + 60_000))

    recent = snap["recent_incidents"]
    assert [r["id"] for r in recent] == [f"I{i:02d}" for i in range(11, 1, -1)]
    assert recent[0] == {"id": "I11", "fault": "oomkilled", "started": T0 + 11_000, "detect_s": 10.2,
                         "outcome": "recovered", "checks": "rollout ✓ ready ✓ restarts ✓ slo 20/20"}
    assert snap["open_incident"]["id"] == "IOPEN" and snap["open_incident"]["stage"] == "recovered"


def test_checks_line_marks_failures():
    v = {"checks": {"rollout_complete": True, "pods_ready": False, "restarts_flat": True, "slo": False},
         "slo": {"requests": 20, "success": 0.6, "pass": False}}
    assert snapshot.checks_line(v) == "rollout ✓ ready ✗ restarts ✓ slo 12/20"
    assert snapshot.checks_line({"checks": {"slo": True}, "slo": None}) == "rollout ✗ ready ✗ restarts ✗ slo ✓"
    assert snapshot.checks_line(None) is None


def test_models_not_probed_without_doctor_file_then_probed(monkeypatch):
    no_cluster(monkeypatch)
    assert not snapshot.DOCTOR_FILE.exists()
    models = snapshot.build_snapshot({})["models"]
    by = {m["task"]: m for m in models}
    assert by["decide"]["model"] == "fastino/GLiNER2.5-Decide"
    assert all(m["status"] == "not probed" and m["ok"] is None for m in models)

    snapshot.DOCTOR_FILE.write_text(json.dumps({"probed_at": 5, "models": {
        "decide": {"ok": True, "ms": 420, "probed_at": 1796540000, "model": "fastino/GLiNER2.5-Decide"}}}),
        encoding="utf-8")
    by = {m["task"]: m for m in snapshot.build_snapshot({})["models"]}
    assert by["decide"] == {"task": "decide", "model": "fastino/GLiNER2.5-Decide", "status": "probed", "ok": True,
                            "ms": 420, "probed_at": 1796540000}
    assert by["classify"]["status"] == "not probed"


def test_chaos_flag_from_env(monkeypatch):
    no_cluster(monkeypatch)
    assert snapshot.build_snapshot({})["chaos_enabled"] is False
    monkeypatch.setenv("ONCALL_CONSOLE_CHAOS", "1")
    assert snapshot.build_snapshot({})["chaos_enabled"] is True
