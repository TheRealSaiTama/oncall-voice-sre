import pytest


@pytest.fixture(autouse=True)
def _isolated_logs(tmp_path, monkeypatch):
    """Keep test runs out of runs/audit.jsonl and runs/approvals.jsonl, which hold the real cluster history."""
    from oncall import approvals, audit, incident
    monkeypatch.setattr(audit, "LOG", tmp_path / "audit.jsonl")
    monkeypatch.setattr(approvals, "QUEUE", tmp_path / "approvals.jsonl")
    from oncall import cli
    monkeypatch.setattr(cli, "DOCTOR_FILE", tmp_path / "doctor.json")
    from oncall.console import snapshot
    monkeypatch.setattr(snapshot, "DOCTOR_FILE", tmp_path / "doctor.json")   # reads what cli doctor writes
    incident._reset()            # an incident opened by one test must not tag the next test's records
    yield
    incident._reset()
