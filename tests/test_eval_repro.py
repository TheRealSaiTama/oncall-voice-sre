"""The frozen eval is reproducible from committed data, in CI, with no API keys. We re-derive the rules-only
triage over eval/snapshots/ and assert the headline: 30/30 on the held-out test split, and never confidently
wrong on either split. This guards against a snapshot or a rules change silently moving the numbers the README
and the pitch cite."""
import glob
import json
import os

from oncall.triage import rules_guess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _score(split: str) -> dict:
    rows = []
    for path in sorted(glob.glob(os.path.join(ROOT, "eval", "snapshots", "*.json"))):
        with open(path, encoding="utf-8") as fh:
            snap = json.load(fh)
        if snap["spec"]["split"] != split or not snap.get("evidence"):
            continue
        gold = snap["spec"]["fault"]
        pred = rules_guess(snap["evidence"]) or "unsure"
        rows.append((snap["spec"]["id"], gold, pred))
    return {
        "n": len(rows),
        "correct": sum(p == g for _, g, p in rows),
        "unsure": sum(p == "unsure" for _, g, p in rows),
        "confident_wrong": [(i, g, p) for i, g, p in rows if p not in (g, "unsure")],
    }


def test_rules_reproduce_30_of_30_on_held_out_test():
    s = _score("test")
    assert s["n"] == 30, f"expected 30 test snapshots, found {s['n']}"
    assert s["confident_wrong"] == [], f"rules made a confident-wrong call: {s['confident_wrong']}"
    assert s["correct"] == 30, f"rules scored {s['correct']}/30, not 30/30"


def test_rules_never_confidently_wrong_on_dev():
    s = _score("dev")
    assert s["n"] == 12, f"expected 12 dev snapshots, found {s['n']}"
    assert s["confident_wrong"] == [], f"rules made a confident-wrong call: {s['confident_wrong']}"
