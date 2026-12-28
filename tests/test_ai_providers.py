import pytest
import ai_providers
from ai_providers import AIUnavailable

def test_fallback_uses_next_configured_provider(monkeypatch):
    calls=[]
    def fake_complete(provider,key,prompt,model=None,system=""):
        calls.append(provider)
        if provider=="gemini":
            raise AIUnavailable("temporary provider error")
        return "ok"
    monkeypatch.setattr(ai_providers,"complete",fake_complete)
    configs={"gemini":{"api_key":"g-key","model":"gemini-test"},
             "openai":{"api_key":"o-key","model":"gpt-test"}}
    result,provider,model=ai_providers.complete_with_fallback(
        configs,"gemini","hello",allow_fallback=True)
    assert result=="ok"
    assert provider=="openai"
    assert model=="gpt-test"
    assert calls==["gemini","openai"]

def test_fallback_disabled_does_not_switch(monkeypatch):
    def fake_complete(provider,key,prompt,model=None,system=""):
        raise AIUnavailable("failed")
    monkeypatch.setattr(ai_providers,"complete",fake_complete)
    configs={"gemini":{"api_key":"g-key"},"openai":{"api_key":"o-key"}}
    with pytest.raises(AIUnavailable):
        ai_providers.complete_with_fallback(configs,"gemini","hello",allow_fallback=False)

def test_no_keys_returns_clear_error():
    with pytest.raises(AIUnavailable,match="No configured API keys"):
        ai_providers.complete_with_fallback({},"gemini","hello")

def test_unknown_provider_is_rejected():
    with pytest.raises(AIUnavailable,match="Unsupported provider"):
        ai_providers.complete("not-a-provider","key","hello")


def test_openrouter_model_pool_tries_next_model(monkeypatch):
    calls=[]
    def fake_complete(provider,key,prompt,model=None,system=""):
        calls.append((provider,model))
        if model=="model-one":
            raise AIUnavailable("rate limited")
        return "ok"
    monkeypatch.setattr(ai_providers,"complete",fake_complete)
    configs={"openrouter":{"api_key":"or-key","model":"model-one\nmodel-two"}}
    result,provider,model=ai_providers.complete_with_fallback(
        configs,"openrouter","hello",allow_fallback=False)
    assert result=="ok"
    assert provider=="openrouter"
    assert model=="model-two"
    assert calls==[("openrouter","model-one"),("openrouter","model-two")]


def test_openrouter_model_pool_accepts_comma_separated_ids(monkeypatch):
    calls=[]
    def fake_complete(provider,key,prompt,model=None,system=""):
        calls.append(model)
        return "ok"
    monkeypatch.setattr(ai_providers,"complete",fake_complete)
    configs={"openrouter":{"api_key":"or-key","model":"first, second"}}
    ai_providers.complete_with_fallback(configs,"openrouter","hello",allow_fallback=False)
    assert calls==["first"]


def test_task_router_uses_task_specific_openrouter_pool(monkeypatch):
    calls=[]
    def fake_complete(provider,key,prompt,model=None,system=""):
        calls.append((provider,model))
        return "task result"
    monkeypatch.setattr(ai_providers,"complete",fake_complete)
    configs={"openrouter":{"api_key":"or-key","model":"generic-model"}}
    routes={"chapter_drafting":"writer-primary:free\\nwriter-backup:free"}
    result,provider,model=ai_providers.complete_for_task(
        "chapter_drafting",configs,"write a chapter",task_routes=routes,allow_fallback=False)
    assert result=="task result"
    assert provider=="openrouter"
    assert model=="writer-primary:free"
    assert calls==[("openrouter","writer-primary:free")]


def test_task_router_uses_selected_provider_until_openrouter_is_configured(monkeypatch):
    calls=[]
    def fake_complete(provider,key,prompt,model=None,system=""):
        calls.append((provider,model))
        return "gemini result"
    monkeypatch.setattr(ai_providers,"complete",fake_complete)
    configs={"gemini":{"api_key":"g-key","model":"gemini-test"}}
    result,provider,model=ai_providers.complete_for_task(
        "research_planning",configs,"plan",preferred_provider="gemini",allow_fallback=False)
    assert result=="gemini result"
    assert provider=="gemini"
    assert model=="gemini-test"
    assert calls==[("gemini","gemini-test")]


def test_task_router_retries_next_model_in_same_task_pool(monkeypatch):
    calls=[]
    def fake_complete(provider,key,prompt,model=None,system=""):
        calls.append(model)
        if model=="primary:free":
            raise AIUnavailable("rate limited")
        return "backup result"
    monkeypatch.setattr(ai_providers,"complete",fake_complete)
    configs={"openrouter":{"api_key":"or-key"}}
    routes={"quality_review":"primary:free\\nbackup:free"}
    result,provider,model=ai_providers.complete_for_task(
        "quality_review",configs,"review",task_routes=routes,allow_fallback=False)
    assert result=="backup result"
    assert provider=="openrouter"
    assert model=="backup:free"
    assert calls==["primary:free","backup:free"]
