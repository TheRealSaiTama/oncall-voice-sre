"""Runbook retrieval: SIE (bge-m3 + Qwen3-Reranker) vs a keyword baseline, on English / Hinglish / Hindi queries.

    python eval/retrieval_bench.py            # keyword baseline + SIE (needs SIE_API_KEY)
    python eval/retrieval_bench.py --no-sie   # keyword baseline only, offline

This is the part simple rules cannot do. The corpus is English, so a keyword search collapses on Hindi and Hinglish
questions, while SIE retrieves the right runbook across all three. Writes eval/results/retrieval-<ts>.json.
A hit means the top-1 result id is one of the query's expected ids.
"""
from __future__ import annotations

import json, os, re, sys, time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from oncall import corpus

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "is", "are", "to", "of", "and", "on", "in", "it", "its", "for", "with", "too", "by",
         "keeps", "never", "cannot", "after", "right", "was", "has", "a", "that", "not"}


def _terms(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 1]


def keyword_index(docs):
    """Classic tf-idf lexical ranker, no dependencies. Enough to be a fair, simple baseline."""
    doc_terms = [Counter(_terms(f"{d.title} {d.text}")) for d in docs]
    df = Counter()
    for c in doc_terms:
        df.update(c.keys())
    n = len(docs)
    import math
    idf = {t: math.log(1 + n / (1 + df[t])) for t in df}
    return doc_terms, idf


def keyword_top1(query, docs, doc_terms, idf):
    q = _terms(query)
    best_i, best_s = 0, -1.0
    for i, c in enumerate(doc_terms):
        s = sum(c[t] * idf.get(t, 0.0) for t in q)
        if s > best_s:
            best_i, best_s = i, s
    return docs[best_i].id, best_s


def run(use_sie: bool) -> dict:
    spec = json.loads((HERE / "retrieval_queries.json").read_text(encoding="utf-8"))
    queries = spec["queries"]
    docs = corpus.load()
    doc_terms, idf = keyword_index(docs)
    sie = None
    if use_sie:
        from oncall.sie import Sie
        sie = Sie()

    rows, agg = [], {}
    for item in queries:
        lang, q, expect = item["lang"], item["q"], set(item["expect"])
        kw_id, kw_score = keyword_top1(q, docs, doc_terms, idf)
        row = {"lang": lang, "q": q, "expect": sorted(expect),
               "keyword": {"top1": kw_id, "hit": kw_id in expect and kw_score > 0}}
        if sie is not None:
            res = corpus.search(sie, q, top=1)
            sie_id = res[0]["id"] if res else None
            row["sie"] = {"top1": sie_id, "score": res[0]["score"] if res else None,
                          "hit": bool(res) and sie_id in expect and res[0]["match"]}
        rows.append(row)
        a = agg.setdefault(lang, {"n": 0, "keyword": 0, "sie": 0})
        a["n"] += 1
        a["keyword"] += int(row["keyword"]["hit"])
        if "sie" in row:
            a["sie"] += int(row["sie"]["hit"])

    total = {"n": len(rows), "keyword": sum(r["keyword"]["hit"] for r in rows),
             "sie": sum(r.get("sie", {}).get("hit", False) for r in rows)}
    out = {"used_sie": use_sie, "by_lang": agg, "total": total, "rows": rows, "t": time.time()}
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"retrieval-{int(time.time())}.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")

    width = max(len(k) for k in agg) if agg else 8
    print(f"{'lang'.ljust(width)}   n   keyword      sie")
    for lang, a in agg.items():
        sie_cell = f"{a['sie']}/{a['n']}" if use_sie else "-"
        print(f"{lang.ljust(width)}  {a['n']:2}   {a['keyword']}/{a['n']:<6}  {sie_cell}")
    sie_tot = f"{total['sie']}/{total['n']}" if use_sie else "-"
    print(f"{'TOTAL'.ljust(width)}  {total['n']:2}   {total['keyword']}/{total['n']:<6}  {sie_tot}")
    print("wrote", path.relative_to(HERE.parent))
    return out


if __name__ == "__main__":
    run(use_sie="--no-sie" not in sys.argv and bool(os.environ.get("SIE_API_KEY") or os.environ.get("SIE_BASE_URL")))
