"""Shared LLM planner resolution for Groq (free tier) and Gemini."""
from __future__ import annotations

import os
from dataclasses import dataclass

from .policy import policy


@dataclass(frozen=True)
class PlannerConfig:
    provider: str
    api_key: str
    model: str
    base_url: str | None = None


def resolve_planner(preferred: str | None = None) -> PlannerConfig:
    """Resolve the active planner provider, API key, model, and optional OpenAI-compatible base URL."""
    cfg = policy()["planner"]
    providers = cfg.get("providers", {})
    want = (preferred or os.environ.get("LLM_PROVIDER") or cfg.get("provider") or "auto").strip().lower()

    if want == "auto":
        for candidate in ("groq", "gemini"):
            key_env = providers.get(candidate, {}).get("api_key_env", f"{candidate.upper()}_API_KEY")
            if os.environ.get(key_env, "").strip():
                want = candidate
                break
        else:
            raise RuntimeError(
                "No planner LLM API key configured. Set GROQ_API_KEY (free at console.groq.com) "
                "or GEMINI_API_KEY in .env."
            )

    if want not in providers:
        raise ValueError(f"Unsupported LLM_PROVIDER {want!r}. Expected one of: {', '.join(providers)}.")

    spec = providers[want]
    key_env = spec["api_key_env"]
    api_key = os.environ.get(key_env, "").strip()
    if not api_key:
        raise RuntimeError(f"Planner provider {want!r} selected, but {key_env} is not set in .env.")

    model = (os.environ.get(spec["model_env"]) or spec["default_model"]).strip()
    return PlannerConfig(provider=want, api_key=api_key, model=model, base_url=spec.get("base_url"))
