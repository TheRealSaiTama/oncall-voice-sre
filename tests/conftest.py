import pytest


@pytest.fixture(autouse=True)
def _isolated_logs(tmp_path, monkeypatch):
    """Keep test runs out of runs/audit.jsonl and runs/approvals.jsonl, which hold the real cluster history."""
    from oncall import approvals, audit
    monkeypatch.setattr(audit, "LOG", tmp_path / "audit.jsonl")
    monkeypatch.setattr(approvals, "QUEUE", tmp_path / "approvals.jsonl")
