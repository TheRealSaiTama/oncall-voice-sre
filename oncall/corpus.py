"""Runbooks and past postmortems: load, embed once with bge-m3 on SIE (cached), retrieve, rerank with Qwen3-Reranker."""
from __future__ import annotations

import hashlib, json, math, re
from dataclasses import dataclass
from pathlib import Path

from .config import ROOT, RUNS, policy

CORPUS = ROOT / "corpus"
INDEX = RUNS / "corpus_index.json"


@dataclass
class Doc:
    id: str
    title: str
    type: str
    text: str
    path: str


def load() -> list[Doc]:
    docs = []
    for p in sorted(CORPUS.glob("*/*.md")):
        raw = p.read_text(encoding="utf-8")
        meta = dict(re.findall(r"^(\w+):\s*(.+)$", raw.split("---")[1], re.M)) if raw.startswith("---") else {}
        body = raw.split("---", 2)[-1].strip()
        parts = p.stem.split("-")
        doc_id = "-".join(parts[:3]) if parts[0] == "PM" and len(parts) >= 3 else "-".join(parts[:2])
        docs.append(Doc(id=doc_id, title=meta.get("title", p.stem),
                        type=meta.get("type", ""), text=body, path=str(p.relative_to(ROOT))))
    return docs


def _cos(a, b):
    na = math.sqrt(sum(x * x for x in a)); nb = math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb + 1e-9)


def index(sie) -> dict:
    docs = load()
    h = hashlib.sha256("".join(d.text for d in docs).encode()).hexdigest()[:12]
    if INDEX.exists():
        cached = json.loads(INDEX.read_text(encoding="utf-8"))
        if cached.get("hash") == h:
            return cached
    vecs = sie.embed([f"{d.title}\n{d.text}" for d in docs])
    out = {"hash": h, "docs": [d.__dict__ for d in docs], "vecs": vecs}
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(out), encoding="utf-8")
    return out


def search(sie, query: str, k: int = 6, top: int = 2) -> list[dict]:
    idx = index(sie)
    qv = sie.embed([query])[0]
    scored = sorted(((i, _cos(qv, v)) for i, v in enumerate(idx["vecs"])), key=lambda x: -x[1])[:k]
    cands = {idx["docs"][i]["id"]: f"{idx['docs'][i]['title']}\n{idx['docs'][i]['text'][:1500]}" for i, _ in scored}
    rr = sie.rerank(query, cands, instruction="Given a Kubernetes incident, find the runbook or past postmortem that explains how to fix it")
    best = sorted(rr.items(), key=lambda x: -x[1])[:top]
    by_id = {d["id"]: d for d in idx["docs"]}
    floor = policy()["thresholds"]["runbook_min"]
    return [{"id": i, "title": by_id[i]["title"], "path": by_id[i]["path"], "score": round(s, 3),
             "type": by_id[i]["type"], "match": s >= floor} for i, s in best]
