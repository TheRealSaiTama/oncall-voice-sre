from unittest.mock import patch

from oncall import kube, triage


def test_unhealthy_flags_restarting_deployment_even_when_ready():
    fake_deploys = [{"metadata": {"name": "orders", "generation": 2},
                     "spec": {"replicas": 2},
                     "status": {"availableReplicas": 2, "updatedReplicas": 2, "observedGeneration": 2, "conditions": []}}]
    fake_pods = [{"metadata": {"name": "orders-abc-123", "labels": {"app": "orders"}},
                  "status": {"containerStatuses": [{"ready": True, "restartCount": 3}]}}]
    with patch.object(kube, "deployments", return_value=fake_deploys), \
         patch.object(kube, "pods", return_value=fake_pods):
        bad = kube.unhealthy()
    assert len(bad) == 1
    assert bad[0]["deployment"] == "orders"
    assert bad[0]["restarting"] is True


def test_relevant_event_filters_deleted_pods_from_prior_incidents():
    deploy_objs = {"orders"}
    active_pods = {"orders-newrs-pod1"}
    assert triage._relevant_event("Warning Failed orders-newrs-pod1: Error: secret not found", deploy_objs, active_pods)
    assert not triage._relevant_event("Warning Failed orders-oldrs-dead: Error: ErrImagePull", deploy_objs, active_pods)
    assert triage._relevant_event("Normal ScalingReplicaSet orders: Scaled up", deploy_objs, active_pods)


def test_evidence_text_filters_boilerplate_and_keeps_tail_log():
    ev = {
        "facts": {
            "pods": [
                {"name": "orders-oom-1", "ready": False, "restarts": 1, "waiting": "CrashLoopBackOff", "last": "OOMKilled"},
                {"name": "orders-ok-2", "ready": True, "restarts": 3, "waiting": None, "last": "Error"},
            ],
            "reasons": ["CrashLoopBackOff", "OOMKilled"],
            "exit_codes": [137],
            "memory_limit": "128Mi",
            "image": "python:3.12-slim",
            "readiness_path": "/readyz",
            "liveness_path": "/healthz",
            "callers_not_ready": [],
        },
        "events": [
            "Normal Created orders-oom-1: Container created",
            "Warning Unhealthy orders-oom-1: Readiness probe failed: dial tcp 10.0.0.1:8080: connect: connection refused",
            "Warning BackOff orders-oom-1: Back-off restarting failed container",
        ],
        "logs": "2026-12-05T18:09:03 INFO orders warming product cache: 300 MiB\n",
    }
    txt = triage.evidence_text(ev)
    assert "OOMKilled" in txt
    assert "memory limit 128Mi" in txt
    assert "Normal Created" not in txt
    assert "dial tcp" not in txt
    assert "warming product cache: 300 MiB" in txt


def test_evidence_text_does_not_treat_liveness_sigkill_137_as_oom():
    ev = {
        "facts": {
            "pods": [{"name": "orders-6c7c-ww8ql", "ready": True, "restarts": 2, "waiting": None, "last": "Error"}],
            "reasons": ["Error"],
            "exit_codes": [137],
            "memory_limit": "128Mi",
            "image": "python:3.12-slim",
            "readiness_path": "/readyz",
            "liveness_path": "/live",
            "callers_not_ready": [],
        },
        "events": ["Warning Unhealthy orders-6c7c-ww8ql: Liveness probe failed: HTTP probe failed with statuscode: 404"],
        "logs": "",
    }
    txt = triage.evidence_text(ev)
    assert "memory limit" not in txt
    assert "liveness /live" in txt


def test_kube_logs_ignores_containerd_unavailable_error():
    with patch.object(kube, "kubectl", return_value=(0, "unable to retrieve container logs for containerd://abc")):
        assert kube.logs("pod-1", previous=True) == ""


def test_unhealthy_flags_surged_rollout_with_unavailable_replicas():
    fake_deploys = [{"metadata": {"name": "redis", "generation": 3},
                     "spec": {"replicas": 1},
                     "status": {"availableReplicas": 1, "updatedReplicas": 1, "unavailableReplicas": 1, "observedGeneration": 3, "conditions": []}}]
    with patch.object(kube, "deployments", return_value=fake_deploys), \
         patch.object(kube, "pods", return_value=[]):
        bad = kube.unhealthy()
    assert len(bad) == 1
    assert bad[0]["deployment"] == "redis"
