"""Multi-provider AI adapters and safe fallback orchestration."""
from __future__ import annotations
import os
from typing import Mapping, Any

class AIUnavailable(RuntimeError):
    """A provider is not configured or could not complete the request."""

PROVIDER_ENV={"openai":"OPENAI_API_KEY","gemini":"GEMINI_API_KEY","aimlapi":"AIMLAPI_API_KEY","openrouter":"OPENROUTER_API_KEY"}
BASE_URLS={"aimlapi":"https://api.aimlapi.com/v1","openrouter":"https://openrouter.ai/api/v1"}
DEFAULT_MODELS={"openai":"gpt-4.1-mini","gemini":"gemini-3.5-flash-lite","aimlapi":"","openrouter":""}

def configured_key(provider: str, supplied: str | None = None) -> str:
    name=(provider or "").strip().lower()
    return (supplied or os.getenv(PROVIDER_ENV.get(name,""),"")).strip()

def complete(provider: str, api_key: str, prompt: str, model: str | None = None,
             system: str = "You are a careful research assistant. Never invent facts or citations.",
             timeout: float = 90.0) -> str:
    name=(provider or "").strip().lower()
    key=configured_key(name,api_key)
    if not key: raise AIUnavailable(f"No API key configured for {name or 'the selected provider'}.")
    selected=(model or os.getenv(f"{name.upper()}_MODEL") or DEFAULT_MODELS.get(name) or "").strip()
    if name=="gemini":
        if not selected: raise AIUnavailable("Enter a Gemini model ID.")
        try:
            from google import genai
            from google.genai import types
            client=genai.Client(api_key=key,http_options=types.HttpOptions(timeout=int(timeout*1000)))
            response=client.models.generate_content(model=selected,contents=system+"\n\n"+prompt,
                config=types.GenerateContentConfig(temperature=0.2))
            result=(response.text or "").strip()
        except Exception as exc: raise AIUnavailable(f"Gemini request failed: {exc}") from exc
    elif name in ("openai","aimlapi","openrouter"):
        if not selected: raise AIUnavailable(f"Enter the exact {name.upper()} model ID from its current model catalogue.")
        try:
            from openai import OpenAI
            kwargs: dict[str,Any]={"api_key":key,"timeout":timeout,"max_retries":1}
            if name in BASE_URLS: kwargs["base_url"]=BASE_URLS[name]
            if name=="openrouter":
                kwargs["default_headers"]={"HTTP-Referer":os.getenv("OPENROUTER_SITE_URL","https://localhost"),
                                           "X-Title":os.getenv("OPENROUTER_APP_NAME","Private E-book Research Studio")}
            client=OpenAI(**kwargs)
            response=client.chat.completions.create(model=selected,
                messages=[{"role":"system","content":system},{"role":"user","content":prompt}],
                temperature=0.2)
            result=(response.choices[0].message.content or "").strip()
        except Exception as exc: raise AIUnavailable(f"{name.upper()} request failed: {exc}") from exc
    else: raise AIUnavailable(f"Unsupported provider: {name}.")
    if not result: raise AIUnavailable(f"{name.upper()} returned an empty response.")
    return result

def complete_with_fallback(configs: Mapping[str,Mapping[str,str]], preferred: str, prompt: str,
                           model_overrides: Mapping[str,str] | None=None,
                           system: str="You are a careful research assistant. Never invent facts or citations.",
                           allow_fallback: bool=True) -> tuple[str,str,str]:
    preferred=(preferred or "").strip().lower()
    order=[preferred]
    if allow_fallback: order.extend(p for p in ("gemini","openai","aimlapi","openrouter") if p!=preferred)
    errors=[]
    for name in order:
        cfg=configs.get(name) or {}
        key=configured_key(name,cfg.get("api_key"))
        if not key: continue
        raw_models=((model_overrides or {}).get(name) or cfg.get("model") or "").strip()
        candidates=[item.strip() for item in raw_models.replace(",", "\n").splitlines() if item.strip()]
        if not candidates:
            candidates=[None]
        for model in candidates:
            try:
                result=complete(name,key,prompt,model,system)
                return result,name,model or DEFAULT_MODELS.get(name,"")
            except AIUnavailable as exc:
                model_label=f" ({model})" if model else ""
                errors.append(f"{name}{model_label}: {exc}")
    detail="; ".join(errors) if errors else "No configured API keys were found."
    raise AIUnavailable("No configured AI provider completed the request. "+detail)
