from oncall import cli, corpus, patches


def test_corpus_ids_unique():
    docs = corpus.load()
    ids = [d.id for d in docs]
    assert len(ids) == len(set(ids)), f"Duplicate corpus IDs: {ids}"
    assert "PM-2026-08" in ids
    assert "RB-002" in ids


def test_patch_oom_prefers_env_revert():
    change = {"template_diff": {"containers[orders].env[CACHE_WARM_MB].value": {"from": "16", "to": "256"}}}
    p = patches.propose("orders", "oomkilled", change, {"memory_limit_mi": 128})
    assert p is not None
    assert p.kind == "set_env"
    assert p.params == {"name": "CACHE_WARM_MB", "value": "16"}


def test_doctor_reports_missing_sie_key_without_crashing(monkeypatch):
    monkeypatch.delenv("SIE_API_KEY", raising=False)
    monkeypatch.delenv("SIE_BASE_URL", raising=False)
    def _missing(*a, **kw):
        raise FileNotFoundError("kubectl not found")
    monkeypatch.setattr(cli, "kubectl", _missing)
    res = cli.run_doctor()
    assert res["env"]["SIE_API_KEY"] == "MISSING"
    assert res["cluster_ok"] is False
    assert "error" in res
