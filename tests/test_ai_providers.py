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
