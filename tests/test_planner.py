from types import SimpleNamespace
import sys
import pytest

from oncall.planner import resolve_planner


def _clear_planner_env(monkeypatch):
    for k in ("LLM_PROVIDER", "GROQ_API_KEY", "GROQ_MODEL", "GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(k, raising=False)


def test_resolve_planner_prefers_groq_in_auto(monkeypatch):
    _clear_planner_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_test")
    cfg = resolve_planner()
    assert cfg.provider == "groq"
    assert cfg.api_key == "gsk_test"
    assert cfg.model == "openai/gpt-oss-120b"
    assert cfg.base_url == "https://api.groq.com/openai/v1"


def test_resolve_planner_falls_back_to_gemini_and_honors_override(monkeypatch):
    _clear_planner_env(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_test")
    assert resolve_planner().provider == "gemini"

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-pro")
    cfg = resolve_planner()
    assert cfg.provider == "gemini"
    assert cfg.model == "gemini-2.5-pro"


def test_resolve_planner_errors_when_key_missing(monkeypatch):
    _clear_planner_env(monkeypatch)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        resolve_planner()

    monkeypatch.setenv("LLM_PROVIDER", "groq")
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        resolve_planner()


def test_bot_build_llm_selects_groq_and_gemini(monkeypatch):
    from pipecat.services.google.llm import GoogleLLMService
    from pipecat.services.groq.llm import GroqLLMService
    from oncall.voice.bot import build_llm

    _clear_planner_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    groq_llm = build_llm("test sys")
    assert isinstance(groq_llm, GroqLLMService)
    assert groq_llm._settings.model == "openai/gpt-oss-120b"
    assert groq_llm._settings.system_instruction == "test sys"

    monkeypatch.setenv("GEMINI_API_KEY", "AIza_test")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    gemini_llm = build_llm("test sys")
    assert isinstance(gemini_llm, GoogleLLMService)


def test_eval_score_plain_uses_groq_json_mode(monkeypatch):
    import eval.score as score

    _clear_planner_env(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    captured = {}

    class FakeCompletions:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content='{"failure_type": "oomkilled", "error_line": "OOMKilled"}'))],
                usage=SimpleNamespace(prompt_tokens=111, completion_tokens=22),
            )

    class FakeOpenAI:
        def __init__(self, api_key, base_url):
            captured["api_key"] = api_key
            captured["base_url"] = base_url
            self.chat = SimpleNamespace(completions=FakeCompletions())

    class FakeAPIStatusError(Exception):
        def __init__(self, status_code=413):
            self.status_code = status_code

    monkeypatch.setitem(
        sys.modules,
        "openai",
        SimpleNamespace(OpenAI=FakeOpenAI, RateLimitError=RuntimeError, APIStatusError=FakeAPIStatusError),
    )
    label, dt, usage = score.plain({"raw": {"pods": "orders OOMKilled"}})
    assert label == "oomkilled"
    assert dt >= 0
    assert usage == {"in": 111, "out": 22}
    assert captured["base_url"] == "https://api.groq.com/openai/v1"
    assert captured["response_format"] == {"type": "json_object"}
