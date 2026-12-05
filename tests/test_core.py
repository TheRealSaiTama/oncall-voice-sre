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


def test_sie_embed_returns_json_serializable_floats():
    import json
    import numpy as np
    from oncall.sie import Sie

    class _FakeClient:
        def encode(self, model, items, output_types=None):
            return [{"dense": np.array([0.1, 0.2], dtype=np.float32)} for _ in items]

    s = Sie(client=_FakeClient())
    vecs = s.embed(["hello"])
    assert json.loads(json.dumps(vecs)) == [[0.10000000149011612, 0.20000000298023224]] or len(vecs[0]) == 2
    assert isinstance(vecs[0], list)
