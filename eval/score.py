"""Step 2: score modes on the frozen snapshots.
  rules  : k8s status fields + keywords, no model (ablation)
  sie    : GLiClass on SIE + agreement/abstain rules (the agent's triage classifier)
  plain  : Gemini given the raw kubectl dumps only, asked for the same JSON
Reports accuracy (abstain counted separately), confident-wrong count, time to diagnosis, and tokens (Gemini usage
metadata; SIE calls and ms from the SIE log). NOTHING HAS BEEN RUN YET. All numbers TBD."""
import argparse, glob, json, os, sys, time
sys.path.insert(0, ".")
from oncall.config import policy
from oncall.triage import evidence_text, rules_guess

LABELS = policy()["failure_types"]


def plain(snap):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    model = os.environ.get("GEMINI_MODEL") or policy()["planner"]["default_model"]
    prompt = ("You are an SRE. From this raw kubectl output, pick the root cause type from: " + ", ".join(LABELS) +
              ", or 'unsure'. Quote the single line that shows it.\n\n" + "\n\n".join(f"## {k}\n{v}" for k, v in snap["raw"].items()))
    t0 = time.time()
    r = client.models.generate_content(model=model, contents=prompt, config=types.GenerateContentConfig(
        response_mime_type="application/json", temperature=0,
        response_schema={"type": "object", "properties": {"failure_type": {"type": "string"}, "error_line": {"type": "string"}},
                         "required": ["failure_type", "error_line"]}))
    j = json.loads(r.text); u = r.usage_metadata
    return j["failure_type"], time.time() - t0, {"in": u.prompt_token_count, "out": u.candidates_token_count}


def sie_mode(snap, sie):
    ev = snap["evidence"]; th = policy()["thresholds"]
    t0 = time.time(); n0 = len(sie.log)
    ranked = sie.classify(evidence_text(ev), LABELS, instruction="What is the root cause of this Kubernetes incident?")
    (top, s1), s2 = ranked[0], (ranked[1][1] if len(ranked) > 1 else 0)
    g = rules_guess(ev)
    pred = "unsure" if s1 < th["classify_min"] or s1 - s2 < th["classify_margin"] or (g and g != top) else top
    return pred, time.time() - t0, {"sie_calls": len(sie.log) - n0}


ap = argparse.ArgumentParser(); ap.add_argument("--mode", choices=["rules", "sie", "plain"], required=True)
ap.add_argument("--split", default="test"); a = ap.parse_args()
sie = None
if a.mode == "sie":
    from oncall.sie import Sie; sie = Sie()
rows = []
for f in sorted(glob.glob("eval/snapshots/*.json")):
    snap = json.load(open(f))
    if snap["spec"]["split"] != a.split or not snap["evidence"]:
        continue
    gold = snap["spec"]["fault"]
    if a.mode == "rules":
        t0 = time.time(); pred = rules_guess(snap["evidence"]) or "unsure"; dt, tok = time.time() - t0, {}
    elif a.mode == "sie":
        pred, dt, tok = sie_mode(snap, sie)
    else:
        pred, dt, tok = plain(snap)
    rows.append({"id": snap["spec"]["id"], "gold": gold, "pred": pred, "s": round(dt, 2), **tok})
n = len(rows)
summ = {"mode": a.mode, "split": a.split, "n": n, "correct": sum(r["pred"] == r["gold"] for r in rows),
        "unsure": sum(r["pred"] == "unsure" for r in rows),
        "confident_wrong": sum(r["pred"] not in (r["gold"], "unsure") for r in rows),
        "median_s": sorted(r["s"] for r in rows)[n // 2] if n else None,
        "tokens_in": sum(r.get("in", 0) for r in rows), "tokens_out": sum(r.get("out", 0) for r in rows)}
out = f"eval/results/{a.mode}-{a.split}-{int(time.time())}.json"
json.dump({"summary": summ, "rows": rows}, open(out, "w"), indent=1)
print(json.dumps(summ))
