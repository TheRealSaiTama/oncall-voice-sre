"""oncall.cli doctor writes runs/doctor.json for the console snapshot (console-api Requirement 1.3)."""
import json

from oncall import cli

SECRET = "sk-test-very-secret-value-123"


class _FakeSie:
    """Stands in for the SIE client: every call logs a record, and guard fails with the key in its message."""

    def __init__(self):
        self.log = []

    def _ok(self, task, out):
        self.log.append({"model": f"fake/{task}", "ms": 5})
        return out

    def classify(self, *a, **kw): return self._ok("classify", {"label": "oomkilled"})
    def decide(self, *a, **kw): return self._ok("decide", "oomkilled")
    def entities(self, *a, **kw): return self._ok("ner", [])
    def embed(self, *a, **kw): return self._ok("embed", [[0.1]])
    def rerank(self, *a, **kw): return self._ok("rerank", ["RB-002"])
    def chat_text(self, *a, **kw): return self._ok("llm", "ok")
    def transcribe(self, *a, **kw): return self._ok("stt", "")

    def guard(self, *a, **kw):
        self.log.append({"model": "fake/guard", "ms": 7})
        raise RuntimeError(f"401 unauthorized for key {SECRET}")

    def summary(self):
        return {"calls": len(self.log)}


def test_doctor_writes_file_with_probed_at_and_no_secrets(monkeypatch, tmp_path):
    out = tmp_path / "doctor.json"
    assert cli.DOCTOR_FILE == out          # conftest redirected it away from the real runs/ dir
    monkeypatch.setenv("SIE_API_KEY", SECRET)
    monkeypatch.setenv("GROQ_API_KEY", SECRET)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(cli, "kubectl", lambda *a, **kw: (0, "Kubernetes control plane is running"))

    res = cli.run_doctor(_FakeSie())

    text = out.read_text(encoding="utf-8")
    saved = json.loads(text)
    assert SECRET not in text
    assert isinstance(saved["probed_at"], int) and saved["probed_at"] == res["probed_at"]
    assert saved["env"]["SIE_API_KEY"] == "SET" and saved["env"]["GEMINI_API_KEY"] == "MISSING"
    assert saved["cluster_ok"] is True
    assert set(saved["models"]) == {"classify", "safety_cls", "decide", "ner", "embed", "rerank", "guard", "llm", "stt"}
    for task, m in saved["models"].items():
        assert isinstance(m["probed_at"], int) and m["probed_at"] >= saved["probed_at"], task
    assert saved["models"]["classify"]["ok"] is True
    assert saved["models"]["guard"]["ok"] is False
    assert list(tmp_path.glob(".doctor-*.tmp")) == []     # atomic write left no temp file behind


def test_doctor_without_sie_key_still_writes_file(monkeypatch, tmp_path):
    monkeypatch.delenv("SIE_API_KEY", raising=False)
    monkeypatch.delenv("SIE_BASE_URL", raising=False)
    def _missing(*a, **kw):
        raise FileNotFoundError("kubectl not found")
    monkeypatch.setattr(cli, "kubectl", _missing)

    cli.run_doctor()

    saved = json.loads((tmp_path / "doctor.json").read_text(encoding="utf-8"))
    assert isinstance(saved["probed_at"], int)
    assert saved["models"] == {} and "error" in saved
