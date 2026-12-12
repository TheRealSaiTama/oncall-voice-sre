import json, os

from oncall.console.events import EventLog


def line(**rec) -> bytes:
    return (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8")


def append(path, data: bytes):
    with open(path, "ab") as f:
        f.write(data)


def test_ids_are_line_numbers(tmp_path):
    p = tmp_path / "audit.jsonl"
    append(p, line(action="a", id="u1") + line(action="b") + line(action="c"))
    log = EventLog(p)
    evs = log.poll()
    assert [(e["id"], e["action"]) for e in evs] == [(1, "a"), (2, "b"), (3, "c")]
    assert evs[0]["audit_id"] == "u1"               # the writer's record id is kept, not lost
    assert log.poll() == []
    append(p, line(action="d"))
    assert [e["id"] for e in log.poll()] == [4]
    assert [e["id"] for e in EventLog(p).all()] == [1, 2, 3, 4]   # same ids after a restart


def test_partial_line_waits_for_newline(tmp_path):
    p = tmp_path / "audit.jsonl"
    full = line(action="half", text="written in two parts")
    append(p, line(action="a") + full[:10])
    log = EventLog(p)
    assert [e["action"] for e in log.poll()] == ["a"]
    assert log.poll() == [] and log.skipped == 0       # never parsed half-written
    append(p, full[10:])
    assert [(e["id"], e["action"]) for e in log.poll()] == [(2, "half")]


def test_since_is_exact(tmp_path):
    p = tmp_path / "audit.jsonl"
    append(p, b"".join(line(n=i) for i in range(1, 8)))
    log = EventLog(p)
    for k in range(0, 9):
        assert [e["id"] for e in log.since(k)] == list(range(k + 1, 8))
    append(p, line(n=8))
    assert [e["n"] for e in log.since(6)] == [7, 8]    # since() reads what was just written


def test_bad_lines_skipped_counted_and_ids_stable(tmp_path):
    p = tmp_path / "audit.jsonl"
    append(p, line(action="a") + b"{not json\n" + b"\xff\xfe\n" + b"[1, 2]\n" + line(action="e"))
    log = EventLog(p)
    assert [(e["id"], e["action"]) for e in log.all()] == [(1, "a"), (5, "e")]
    assert log.skipped == 3


def test_missing_file_then_created(tmp_path):
    p = tmp_path / "runs" / "audit.jsonl"
    log = EventLog(p)
    assert log.poll() == [] and log.all() == [] and log.since(0) == []
    p.parent.mkdir()
    append(p, line(action="a"))
    assert [e["id"] for e in log.poll()] == [1]


def test_truncated_or_replaced_file_rereads_from_start(tmp_path):
    p = tmp_path / "audit.jsonl"
    append(p, line(action="a") + line(action="b"))
    log = EventLog(p)
    assert len(log.poll()) == 2
    p.write_bytes(line(action="x"))                      # truncated
    assert [(e["id"], e["action"]) for e in log.poll()] == [(1, "x")]
    tmp = tmp_path / "new.jsonl"
    tmp.write_bytes(line(action="y") + line(action="z"))
    os.replace(tmp, p)                                   # replaced by a different, longer file
    assert [(e["id"], e["action"]) for e in log.poll()] == [(1, "y"), (2, "z")]


def test_devanagari_round_trip(tmp_path):
    p = tmp_path / "audit.jsonl"
    text = "हाँ, apply कर दो"
    append(p, line(action="transcript_turn", text=text))
    assert EventLog(p).all()[0]["text"] == text
