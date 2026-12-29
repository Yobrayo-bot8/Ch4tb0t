"""Multi-provider AI adapters and task-aware model routing."""
from __future__ import annotations
import os
from typing import Mapping, Any

class AIUnavailable(RuntimeError):
    """A provider is not configured or could not complete the request."""

PROVIDER_ENV={"openai":"OPENAI_API_KEY","gemini":"GEMINI_API_KEY","aimlapi":"AIMLAPI_API_KEY","openrouter":"OPENROUTER_API_KEY"}
BASE_URLS={"aimlapi":"https://api.aimlapi.com/v1","openrouter":"https://openrouter.ai/api/v1"}
DEFAULT_MODELS={"openai":"gpt-4.1-mini","gemini":"gemini-3.5-flash-lite","aimlapi":"","openrouter":""}
DEFAULT_OPENROUTER_POOL=[
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-lightning:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "prime-intellect/intellect-4:free",
    "z-ai/glm-5.3:free",
    "recursive/flint-v1.1:free",
]

# Exact OpenRouter IDs supplied by the user. These are candidates, not claims of
# guaranteed quality, image support, uptime, or permanent free availability.
DEFAULT_TASK_ROUTES={
    "research_planning": [
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "z-ai/glm-5.3:free",
        "prime-intellect/intellect-4:free",
        "recursive/flint-v1.1:free",
    ],
    "chapter_drafting": [
        "google/gemma-4-31b-it:free",
        "google/gemma-4-26b-a4b-it:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
    ],
    "quality_review": [
        "z-ai/glm-5.3:free",
        "prime-intellect/intellect-4:free",
        "recursive/flint-v1.1:free",
    ],
    "fast_classification": [
        "nvidia/nemotron-3.5-lightning:free",
    ],
    "visual_analysis": [
        "nvidia/nemotron-3.5-super-vl:free",
    ],
}

def parse_model_pool(value: str | None) -> list[str]:
    return list(dict.fromkeys(item.strip() for item in (value or "").replace(",", "\n").splitlines() if item.strip()))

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
        candidates=parse_model_pool(raw_models) or [None]
        for model in candidates:
            try:
                result=complete(name,key,prompt,model,system)
                return result,name,model or DEFAULT_MODELS.get(name,"")
            except AIUnavailable as exc:
                model_label=f" ({model})" if model else ""
                errors.append(f"{name}{model_label}: {exc}")
    detail="; ".join(errors) if errors else "No configured API keys were found."
    raise AIUnavailable("No configured AI provider completed the request. "+detail)

def complete_for_task(task: str, configs: Mapping[str,Mapping[str,str]], prompt: str,
                      preferred_provider: str="openrouter",
                      model_overrides: Mapping[str,str] | None=None,
                      task_routes: Mapping[str,str] | None=None,
                      system: str="You are a careful research assistant. Never invent facts or citations.",
                      allow_fallback: bool=True) -> tuple[str,str,str]:
    """Use a task-specific ordered OpenRouter pool, then optional provider fallback."""
    route_text=(task_routes or {}).get(task)
    if route_text is None:
        route_text="\n".join(DEFAULT_TASK_ROUTES.get(task,[]))
    route_models=parse_model_pool(route_text)
    openrouter_ready=bool(configured_key("openrouter",(configs.get("openrouter") or {}).get("api_key")))
    preferred=(preferred_provider or "").strip().lower()
    if openrouter_ready and route_models:
        overrides=dict(model_overrides or {})
        overrides["openrouter"]="\n".join(route_models)
        return complete_with_fallback(configs,"openrouter",prompt,overrides,system,allow_fallback)
    # Until OpenRouter is configured, use the selected provider. This avoids
    # silently requiring an unconfigured specialist key.
    if preferred not in PROVIDER_ENV:
        raise AIUnavailable("Choose and configure an AI provider, or configure OpenRouter for task routing.")
    return complete_with_fallback(configs,preferred,prompt,model_overrides,system,allow_fallback)


def complete_image_for_task(task: str, configs: Mapping[str, Mapping[str, str]], prompt: str,
                            image_bytes: bytes, mime_type: str = "image/png",
                            preferred_provider: str = "openrouter",
                            task_routes: Mapping[str, str] | None = None,
                            timeout: float = 90.0) -> tuple[str, str, str]:
    """Send an uploaded image to a configured multimodal model for visual inspection."""
    import base64
    route_text = (task_routes or {}).get(task)
    if route_text is None:
        route_text = "\\n".join(DEFAULT_TASK_ROUTES.get(task, []))
    models = parse_model_pool(route_text)
    candidates = []
    if configured_key("openrouter", (configs.get("openrouter") or {}).get("api_key")):
        candidates.extend(("openrouter", model) for model in models)
    provider_order = [preferred_provider] + [name for name in ("gemini", "openai", "aimlapi") if name != preferred_provider]
    for provider_name in provider_order:
        if provider_name not in {"gemini", "openai", "aimlapi"}:
            continue
        cfg = configs.get(provider_name) or {}
        model = str(cfg.get("model", "")).strip()
        if configured_key(provider_name, cfg.get("api_key")) and model:
            candidates.append((provider_name, model))
    errors = []
    for provider, model in candidates:
        try:
            key = configured_key(provider, (configs.get(provider) or {}).get("api_key"))
            if provider == "gemini":
                from google import genai
                from google.genai import types
                client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=int(timeout * 1000)))
                response = client.models.generate_content(
                    model=model,
                    contents=[prompt, types.Part.from_bytes(data=image_bytes, mime_type=mime_type)],
                    config=types.GenerateContentConfig(temperature=0.1),
                )
                result = (response.text or "").strip()
            else:
                from openai import OpenAI
                kwargs: dict[str, Any] = {"api_key": key, "timeout": timeout, "max_retries": 1}
                if provider in BASE_URLS:
                    kwargs["base_url"] = BASE_URLS[provider]
                if provider == "openrouter":
                    kwargs["default_headers"] = {
                        "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "https://localhost"),
                        "X-Title": os.getenv("OPENROUTER_APP_NAME", "YOBRIX AI"),
                    }
                data_url = "data:" + mime_type + ";base64," + base64.b64encode(image_bytes).decode("ascii")
                client = OpenAI(**kwargs)
                response = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "system", "content": "Inspect only what is visibly present. Do not infer hidden values or expose personal information."},
                              {"role": "user", "content": [
                                  {"type": "text", "text": prompt},
                                  {"type": "image_url", "image_url": {"url": data_url}},
                              ]}],
                    temperature=0.1,
                )
                result = (response.choices[0].message.content or "").strip()
            if result:
                return result, provider, model
            errors.append(f"{provider} {model}: empty visual response")
        except Exception as exc:
            errors.append(f"{provider} {model}: {exc}")
    raise AIUnavailable("No configured multimodal model completed the image review. " + "; ".join(errors[:5]))
