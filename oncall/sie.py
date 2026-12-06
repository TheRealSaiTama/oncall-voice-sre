"""Thin wrapper over sie_sdk.SIEClient (sie-sdk 0.11.6). Call shapes follow the ones checked for the udhaar project
(see ../../inferathon-udhaar/sie-notes.md). Every call is logged with model, task, ms and the gateway's usage block,
so the eval can report SIE time and credits per incident.

No key on the build box yet, so NONE of these calls has been run live. First live run: `python -m oncall.cli doctor`."""
from __future__ import annotations

import json, os, re, time
from typing import Any, Callable

from sie_sdk import SIEClient, SIEError
from sie_sdk.types import Item

from .config import policy

try:
    from sie_sdk import InsufficientCreditsError, RateLimitError, SpendLimitError
    _NO_FALLBACK: tuple[type[Exception], ...] = (InsufficientCreditsError, RateLimitError, SpendLimitError)
except ImportError:  # pragma: no cover
    _NO_FALLBACK = ()


class Sie:
    def __init__(self, client: Any | None = None):
        self.models: dict[str, dict] = policy()["models"]
        self.client = client or SIEClient(
            base_url=os.environ.get("SIE_BASE_URL") or None,
            api_key=os.environ.get("SIE_API_KEY") or None,
            timeout_s=float(os.environ.get("SIE_TIMEOUT_S", "300")),
        )
        self.log: list[dict] = []

    def run(self, task: str, fn: Callable[[str], Any]) -> tuple[Any, str]:
        cfg = self.models[task]
        tried = []
        for model in [cfg.get("primary"), cfg.get("fallback")]:
            if not model:
                continue
            t0 = time.time()
            try:
                out = fn(model)
                usage = out.get("request") if isinstance(out, dict) else None
                self.log.append({"task": task, "model": model, "ms": int((time.time() - t0) * 1000), "ok": True,
                                 "fallback": bool(tried), "usage": usage})
                return out, model
            except _NO_FALLBACK:
                raise
            except SIEError as e:
                tried.append(model)
                self.log.append({"task": task, "model": model, "ms": int((time.time() - t0) * 1000), "ok": False,
                                 "error": f"{type(e).__name__}: {str(e)[:160]}"})
        raise RuntimeError(f"SIE task '{task}' failed on every configured model: {tried}")

    # speech ---------------------------------------------------------------------------------
    def transcribe(self, audio: bytes, fmt: str = "wav", language: str | None = None) -> str:
        lang = language or self.models["stt"].get("language_hint")
        res, _ = self.run("stt", lambda m: self.client.extract(
            m, Item(audio={"data": audio, "format": fmt}), options={"language": lang} if lang else None))
        return ((res.get("data") or {}).get("text") or "").strip()

    # classification -------------------------------------------------------------------------
    def classify(self, text: str, labels: dict[str, str], task: str = "classify",
                 instruction: str | None = None) -> list[tuple[str, float]]:
        """GLiClass zero-shot. Returns [(label, score)] best first. Labels are passed as their descriptions
        and mapped back, because GLiClass reads the label text."""
        desc2key = {v: k for k, v in labels.items()}

        def go(model: str) -> Any:
            if "Decide" in model:
                schema = {"t": {"type": "choice", "instructions": instruction or "Which one fits?",
                                "criteria": labels}}
                return self.client.extract(model, Item(text=text), output_schema=schema)
            return self.client.extract(model, Item(text=text), labels=list(labels.values()),
                                       **({"instruction": instruction} if instruction else {}))

        res, _ = self.run(task, go)
        if res.get("data") and "t" in res["data"]:
            probs = res["data"]["t"]["probabilities"]
            return sorted(((k, float(v)) for k, v in probs.items()), key=lambda x: -x[1])
        out = [(desc2key.get(c["label"], c["label"]), float(c["score"])) for c in res.get("classifications", [])]
        return sorted(out, key=lambda x: -x[1])

    def decide(self, text: str, labels: dict[str, str], instruction: str) -> list[tuple[str, float]]:
        return self.classify(text, labels, task="decide", instruction=instruction)

    # extraction -----------------------------------------------------------------------------
    def entities(self, text: str, labels: list[str]) -> list[dict]:
        res, _ = self.run("ner", lambda m: self.client.extract(m, Item(text=text), labels=labels))
        return [{"text": e["text"], "label": e["label"], "score": round(float(e["score"]), 3)}
                for e in res.get("entities", [])]

    def chat_json(self, system: str, user: str, schema: dict, name: str, max_tokens: int = 600) -> dict:
        res, model = self.run("llm", lambda m: self.client.chat_completions(
            m, [{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_completion_tokens=max_tokens, temperature=0.0,
            response_format={"type": "json_schema", "json_schema": {"name": name, "schema": schema, "strict": True}}))
        ch = res["choices"][0]
        if ch.get("finish_reason") not in (None, "stop"):
            raise RuntimeError(f"{model} reply cut off ({ch.get('finish_reason')})")
        return json.loads(ch["message"]["content"])

    def chat_text(self, system: str, user: str, max_tokens: int = 500) -> str:
        res, _ = self.run("llm", lambda m: self.client.chat_completions(
            m, [{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_completion_tokens=max_tokens, temperature=0.2))
        return (res["choices"][0]["message"].get("content") or "").strip()

    # retrieval ------------------------------------------------------------------------------
    def embed(self, texts: list[str]) -> list[list[float]]:
        res, _ = self.run("embed", lambda m: self.client.encode(m, [Item(text=t) for t in texts], output_types=["dense"]))
        # SIE returns numpy arrays (seen live 2026-12-06); plain lists keep the corpus index JSON-serialisable.
        return [[float(x) for x in r["dense"]] for r in res]

    def rerank(self, query: str, docs: dict[str, str], instruction: str) -> dict[str, float]:
        """{doc_id: probability-like score}. Qwen3-Reranker on SIE returns log-softmax scores (checked in the docs,
        not live yet), so exp() is applied when a score is <= 0. bge-reranker returns a logit: sigmoid it."""
        import math
        items = [Item(id=k, text=v) for k, v in docs.items()]
        res, model = self.run("rerank", lambda m: self.client.score(m, Item(text=query), items, instruction=instruction))
        out = {}
        for s in res["scores"]:
            x = float(s["score"])
            if "Qwen3-Reranker" in model:
                out[s["item_id"]] = math.exp(x) if x <= 0 else x
            else:
                out[s["item_id"]] = 1 / (1 + math.exp(-x))
        return out

    # guard ----------------------------------------------------------------------------------
    def guard(self, text: str) -> str:
        """Safe | Unsafe | Controversial | Error. Error is never treated as Safe."""
        def go(model: str) -> Any:
            if "gliguard" in model:
                return self.client.extract(model, Item(text=text), labels=["safe", "unsafe"])
            return self.client.chat_completions(model, [{"role": "user", "content": text}], max_tokens=64, temperature=0)

        res, _ = self.run("guard", go)
        if "classifications" in res:
            return "Safe" if res["classifications"][0]["label"] == "safe" else "Unsafe"
        raw = res["choices"][0]["message"].get("content") or ""
        m = re.search(r"Safety:\s*(Safe|Unsafe|Controversial)", raw, re.I)
        return m.group(1).capitalize() if m else "Error"

    def summary(self) -> dict:
        ok = [c for c in self.log if c["ok"]]
        return {"calls": len(self.log), "ok": len(ok), "ms": sum(c["ms"] for c in self.log),
                "by_model": {m: sum(1 for c in ok if c["model"] == m) for m in {c["model"] for c in ok}}}
