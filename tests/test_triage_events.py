"""investigate() writes investigation_step events around each step and an extended diagnosis event
(console-api Requirements 5.1, 5.2, 5.3)."""
from unittest.mock import patch

from oncall import audit, incident, triage

STEPS = ["collect", "classify", "error_line", "entities", "cite", "propose"]


class FakeSie:
    def __init__(self, ranked, model="fastino/GLiNER2.5-Decide"):
        self.ranked = ranked
        self.model = model
        self.log = [{"task": "decide", "model": "old/model", "ok": True}]

    def classify(self, text, labels, task="classify", instruction=None):
        self.log.append({"task": task, "model": "broken/model", "ok": False})
        self.log.append({"task": task, "model": self.model, "ok": True})
        return self.ranked

    def rerank(self, query, cands, instruction=None):
        return {k: (1.0 if "OOMKilled" in v else 0.1) for k, v in cands.items()}

    def entities(self, text, labels):
        return [{"label": "memory size", "text": "128Mi", "score": 0.9}]


class FakePatch:
    why = "memory limit too low"

    def describe(self):
        return "kubectl set resources deployment/orders --limits=memory=256Mi"


CHANGE = {"change_cause": "lower memory", "revision": 3}


def _evidence():
    return {
        "facts": {"pods": [{"name": "orders-1", "ready": False, "restarts": 2, "waiting": "CrashLoopBackOff",
                            "last": "OOMKilled"}],
                  "reasons": ["CrashLoopBackOff", "OOMKilled"], "exit_codes": [137], "memory_limit": "128Mi",
                  "memory_limit_mi": 128, "image": "python:3.12-slim", "readiness_path": "/readyz",
                  "liveness_path": "/healthz", "callers_not_ready": [], "secret_refs": {}},
        "logs": "INFO warming cache\nERROR container OOMKilled exit 137\n",
        "events": ["Warning BackOff orders-1: Back-off restarting failed container"],
        "change": CHANGE, "collect_s": 0.01,
    }


CITES = [{"id": "RB-002", "title": "OOMKilled", "path": "corpus/runbooks/RB-002-oomkilled.md", "score": 0.91,
          "type": "runbook", "match": True},
         {"id": "PM-2026-08", "title": "Cache OOM", "path": "corpus/postmortems/PM-2026-08-cache-oom.md",
          "score": 0.2, "type": "postmortem", "match": False}]


def _run(sie, proposed=FakePatch()):
    with patch.object(triage, "collect", return_value=_evidence()), \
         patch.object(triage.corpus, "search", return_value=CITES), \
         patch.object(triage.patches, "propose", return_value=proposed) as prop:
        d = triage.investigate(sie, "orders")
    return d, audit.read(), prop


def _steps(recs):
    return [(r["step"], r["phase"]) for r in recs if r["action"] == "investigation_step"]


def test_each_step_is_started_then_finished_in_order():
    _, recs, _ = _run(FakeSie([("oomkilled", 0.9), ("bad_probe", 0.05), ("bad_image", 0.03), ("x", 0.01)]))
    assert _steps(recs) == [(s, p) for s in STEPS for p in ("started", "finished")]
    for r in recs:
        if r["action"] == "investigation_step" and r["phase"] == "finished":
            assert r["duration_s"] >= 0
        if r["action"] == "investigation_step" and r["phase"] == "started":
            assert "duration_s" not in r
    # steps come before the diagnosis
    assert recs[-1]["action"] == "diagnosis"


def test_diagnosis_event_carries_ranked_model_guess_entities_change_and_scored_citations():
    d, recs, _ = _run(FakeSie([("oomkilled", 0.9), ("bad_probe", 0.05), ("bad_image", 0.03), ("x", 0.01)]))
    diag = next(r for r in recs if r["action"] == "diagnosis")
    assert diag["diagnosis"] == d.id and diag["deployment"] == "orders"
    assert diag["failure_type"] == "oomkilled" and diag["confidence"] == 0.9
    assert diag["ranked"] == [["oomkilled", 0.9], ["bad_probe", 0.05], ["bad_image", 0.03]]
    assert diag["model"] == "fastino/GLiNER2.5-Decide"          # last successful decide call, not the failed one
    assert diag["rules_guess"] == "oomkilled"
    assert diag["entities"] == [{"label": "memory size", "text": "128Mi", "score": 0.9}]
    assert diag["last_change"] == CHANGE
    assert diag["citations"] == [{"id": "RB-002", "title": "OOMKilled", "score": 0.91, "match": True},
                                 {"id": "PM-2026-08", "title": "Cache OOM", "score": 0.2, "match": False}]
    assert "OOMKilled" in diag["error_line"]
    assert diag["unsure"] is False and diag["reason"] is None
    assert diag["patch"] == FakePatch().describe()
    assert "timings" in diag


def test_unsure_diagnosis_keeps_flag_and_reason_and_skips_patch():
    _, recs, prop = _run(FakeSie([("oomkilled", 0.3), ("bad_probe", 0.25)]))
    diag = next(r for r in recs if r["action"] == "diagnosis")
    assert diag["unsure"] is True
    assert diag["reason"] == "classifier top score 0.30 is below 0.5"
    assert diag["failure_type"] is None and diag["patch"] is None
    prop.assert_not_called()
    assert ("propose", "finished") in _steps(recs)              # the step still pairs up


def test_model_falls_back_to_policy_when_sie_log_has_no_successful_decide():
    sie = FakeSie([("oomkilled", 0.9), ("bad_probe", 0.05)])
    sie.classify = lambda *a, **k: sie.ranked                    # no log entries at all
    sie.log = [{"task": "decide", "model": "x/y", "ok": False}, {"task": "ner", "model": "a/b", "ok": True}]
    _, recs, _ = _run(sie)
    diag = next(r for r in recs if r["action"] == "diagnosis")
    assert diag["model"] == "fastino/GLiNER2.5-Decide"


def test_step_events_carry_the_open_incident_id():
    iid = incident.open_incident({"deployment": "orders", "why": "not ready"})
    _, recs, _ = _run(FakeSie([("oomkilled", 0.9), ("bad_probe", 0.05)]))
    new = [r for r in recs if r["action"] in ("investigation_step", "diagnosis")]
    assert new and all(r["incident"] == iid for r in new)
