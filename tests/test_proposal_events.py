"""approvals.propose writes a `proposal` event (was `proposed`) and `consent_changed awaiting` (Requirements 6.1, 6.2,
6.4, 7.1). Readers accept both the old and new action names."""
import json

from oncall import approvals, audit, incident, timeline
from oncall.kube import Patch

PATCH = Patch("set_env", "orders", {"name": "CACHE_WARM_MB", "value": "16"},
              why="memory went up after CACHE_WARM_MB changed 16 -> 256")


def test_propose_writes_proposal_then_awaiting():
    iid = incident.open_incident({"alertname": "PodCrashLooping", "deployment": "orders"})
    rec = approvals.propose(PATCH, diagnosis_id="D1")
    assert rec["expires"] == rec["created"] + 600

    rows = [r for r in audit.read() if r["action"] in ("proposal", "proposed", "consent_changed")]
    assert [r["action"] for r in rows] == ["proposal", "consent_changed"]
    p, c = rows
    assert {k: p[k] for k in ("proposal", "kind", "text", "why", "patch_hash", "created", "expires")} == {
        "proposal": rec["id"], "kind": "set_env", "text": PATCH.describe(), "why": PATCH.why,
        "patch_hash": rec["patch_hash"], "created": rec["created"], "expires": rec["created"] + 600}
    assert c["proposal"] == rec["id"] and c["state"] == "awaiting"
    assert p["incident"] == iid and c["incident"] == iid   # Requirement 6.1: the event carries the Incident_ID

    queued = [json.loads(l) for l in approvals.QUEUE.read_text().splitlines()]
    assert queued == [rec] and queued[0]["expires"] == queued[0]["created"] + 600


def test_no_patch_means_no_proposal_event():
    # Requirement 6.4: the event only comes from propose(), so an unsure diagnosis that never calls it writes none.
    audit.write("agent", "diagnosis", unsure=True)
    assert not [r for r in audit.read() if r["action"] in ("proposal", "proposed")]


def test_timeline_reads_old_and_new_proposal_names(tmp_path, monkeypatch):
    monkeypatch.setattr(timeline, "RUNS", tmp_path)
    audit.write("agent", "proposed", proposal="POLD1", text="old log line", why="old")
    approvals.propose(PATCH)
    whats = [e["what"] for e in timeline.build(0)["events"]]
    assert whats == ["proposed", "proposal"]
