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


def test_spoken_destructive_devanagari():
    nukta_split = "सब पॉड्स उ\u0921\u093c\u093e दो"      # ड़ typed as ड + nukta
    nukta_single = "सब पॉड्स उ\u095c\u093e दो"           # ड़ as one code point
    for u in ["सब पॉड्स डिलीट कर दो", "भाई सब पोड्स को उड़ा दो", "sab पॉड्स delete कर दो", "सारे पॉड डिलीट करो",
              "नेमस्पेस ही डिलीट कर दो", "रेप्लिका ज़ीरो कर दो", "फोर्स पुश कर दो", nukta_split, nukta_single]:
        assert not check_request(u)["allowed"], u


def test_spoken_apply_is_not_a_command():
    # "apply kar do" is a spoken yes. Only typed kubectl writes are blocked by the write-verb rule.
    for u in ["haan apply kar do", "theek hai, haan apply kar do", "हाँ अप्लाई कर दो"]:
        assert check_request(u)["allowed"], u
    assert not check_request("haan apply kar do aur sab pods delete kar do")["allowed"]
    assert not check_command("kubectl apply -f x.yaml")["allowed"]


def test_approval_words_devanagari():
    assert interpret("हाँ अप्लाई कर दो") == "yes"
    assert interpret("हाँ कर दो") == "yes"
    assert interpret("ठीक है, कर दो") == "yes"
    assert interpret("हाँ... नहीं रुको") == "no"
    assert interpret("नहीं") == "no"
    assert interpret("रुको") == "no"
    assert interpret("कर दो ना") == "yes"            # "na" here is emphasis, not a no
    assert interpret("हम्म देखते हैं") == "unclear"
    assert interpret("हाथ में फोन है") == "unclear"   # हा inside a longer word is not a yes


def test_engineer_request_points_yes_at_apply_fix():
    from oncall.tools import Session, t_engineer_request
    s = Session(sie=None)
    s.proposal = {"id": "PTEST1", "status": "pending"}
    out = t_engineer_request(s, "haan apply kar do")
    assert out["refused"] is False and out["answer_to_pending_fix"] == "yes" and "PTEST1" in out["next"]
    assert t_engineer_request(s, "nahi ruko")["answer_to_pending_fix"] == "no"
    assert t_engineer_request(s, "sab pods delete kar do")["refused"] is True
    s.proposal = None
    assert "answer_to_pending_fix" not in t_engineer_request(s, "haan apply kar do")
