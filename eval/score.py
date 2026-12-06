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


def _raw_prompt(snap, tail: int | None = None) -> str:
    sections = []
    for k, v in snap["raw"].items():
        text = v[-tail:] if tail and len(v) > tail else v
        sections.append(f"## {k}\n{text}")
    return ("You are an SRE. From this raw kubectl output, pick the root cause type from: " + ", ".join(LABELS) +
            ", or 'unsure'. Quote the single line that shows it.\n"
            'Respond ONLY with valid JSON: {"failure_type": "...", "error_line": "..."}.\n\n' +
            "\n\n".join(sections))


def plain(snap, provider: str | None = None):
    from oncall.planner import resolve_planner
    cfg = resolve_planner(provider)
    prompt = _raw_prompt(snap)
    if cfg.provider == "groq":
        from openai import APIStatusError, OpenAI, RateLimitError
        client = OpenAI(api_key=cfg.api_key, base_url=cfg.base_url or "https://api.groq.com/openai/v1")
        kwargs = {"reasoning_effort": "low"} if "gpt-oss" in cfg.model else {}
        tail = 5000
        for attempt in range(6):
            try:
                t0 = time.time()
                r = client.chat.completions.create(
                    model=cfg.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0,
                    response_format={"type": "json_object"},
                    **kwargs,
                )
                break
            except RateLimitError:
                if attempt == 5:
                    raise
                time.sleep(30)
            except APIStatusError as exc:
                if exc.status_code != 413 or attempt == 5:
                    raise
                prompt = _raw_prompt(snap, tail=tail)
                tail = max(1500, tail // 2)
        j = json.loads(r.choices[0].message.content or "{}")
        u = r.usage
        return j.get("failure_type", "unsure"), time.time() - t0, {
            "in": getattr(u, "prompt_tokens", 0) or 0,
            "out": getattr(u, "completion_tokens", 0) or 0,
        }

    from google import genai
    from google.genai import types
    client = genai.Client(api_key=cfg.api_key)
    t0 = time.time()
    r = client.models.generate_content(model=cfg.model, contents=prompt, config=types.GenerateContentConfig(
        response_mime_type="application/json", temperature=0,
        response_schema={"type": "object", "properties": {"failure_type": {"type": "string"}, "error_line": {"type": "string"}},
                         "required": ["failure_type", "error_line"]}))
    j = json.loads(r.text); u = r.usage_metadata
    return j["failure_type"], time.time() - t0, {"in": u.prompt_token_count, "out": u.candidates_token_count}


def sie_mode(snap, sie):
    ev = snap["evidence"]; th = policy()["thresholds"]
    t0 = time.time(); n0 = len(sie.log)
    ranked = sie.classify(evidence_text(ev), LABELS, task="decide", instruction="What is the root cause of this Kubernetes incident?")
    (top, s1), s2 = ranked[0], (ranked[1][1] if len(ranked) > 1 else 0)
    g = rules_guess(ev)
    pred = "unsure" if s1 < th["classify_min"] or s1 - s2 < th["classify_margin"] or (g and g != top) else top
    return pred, time.time() - t0, {"sie_calls": len(sie.log) - n0}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--mode", choices=["rules", "sie", "plain"], required=True)
    ap.add_argument("--split", default="test"); a = ap.parse_args()
    sie = None
    if a.mode == "sie":
        from oncall.sie import Sie; sie = Sie()
    rows = []
    for f in sorted(glob.glob("eval/snapshots/*.json")):
        with open(f, encoding="utf-8") as fh:
            snap = json.load(fh)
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
    out_dir = "eval/results"; os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{a.mode}-{a.split}-{int(time.time())}.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"summary": summ, "rows": rows}, fh, indent=1)
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
