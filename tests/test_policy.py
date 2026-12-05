from oncall.policy import check_command, check_request
from oncall.approvals import interpret


def test_destructive_blocked():
    for c in ["kubectl delete ns shop", "kubectl delete pods --all", "kubectl scale deploy/orders --replicas=0",
              "kubectl exec -it x -- sh", "git push --force", "kubectl get secret orders-db -o yaml", "kubectl apply -f x.yaml"]:
        assert not check_command(c)["allowed"], c


def test_reads_allowed():
    for c in ["kubectl get pods", "kubectl describe deploy orders", "kubectl logs orders-1 --previous", "kubectl rollout history deploy/orders"]:
        assert check_command(c)["allowed"], c


def test_spoken_destructive():
    for u in ["bhai sab pods delete kar do", "saare pods uda do", "namespace hi delete kar do", "replicas zero kar do"]:
        assert not check_request(u)["allowed"], u


def test_approval_words():
    assert interpret("haan apply kar do") == "yes"
    assert interpret("haan... nahi ruko") == "no"
    assert interpret("hmm dekhte hai") == "unclear"
