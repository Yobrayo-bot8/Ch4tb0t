"""Multimodal image-model routing for the YOBRIX screenshot annotation studio."""
from __future__ import annotations

import base64
import os
from typing import Any

from openai import OpenAI

PROVIDER_ENV = {
    "openrouter": "OPENROUTER_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "openai": "OPENAI_API_KEY",
    "aimlapi": "AIMLAPI_API_KEY",
}
BASE_URLS = {
    "openrouter": "https://openrouter.ai/api/v1",
    "aimlapi": "https://api.aimlapi.com/v1",
}

# These are existing pretrained multimodal models. They inspect the screenshot;
# YOBRIX itself only validates the returned coordinates and renders the marks.
DEFAULT_TASK_ROUTES = {
    "visual_analysis": [
        "nvidia/nemotron-3.5-super-vl",
        "google/gemma-4-31b-it:free",
    ],
}

# Annotation plans are short JSON documents. Never ask providers for huge
# default output budgets (some providers otherwise advertise 131k+ tokens).
ANNOTATION_MAX_OUTPUT_TOKENS = 4096


class AIUnavailable(RuntimeError):
    """No configured multimodal provider/model could complete the image request."""


def parse_model_pool(value: str | None) -> list[str]:
    return list(dict.fromkeys(
        item.strip()
        for item in (value or "").replace(",", "\n").splitlines()
        if item.strip()
    ))


def configured_key(provider: str, supplied: str | None = None) -> str:
    name = (provider or "").strip().lower()
    env_name = PROVIDER_ENV.get(name, "")
    return (supplied or (os.getenv(env_name, "") if env_name else "")).strip()


def _openai_compatible_image(provider: str, key: str, model: str,
                             prompt: str, image_bytes: bytes, mime_type: str,
                             timeout: float) -> str:
    kwargs: dict[str, Any] = {"api_key": key, "timeout": timeout, "max_retries": 0}
    if provider in BASE_URLS:
        kwargs["base_url"] = BASE_URLS[provider]
    if provider == "openrouter":
        kwargs["default_headers"] = {
            "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "https://localhost"),
            "X-Title": os.getenv("OPENROUTER_APP_NAME", "YOBRIX AI Screenshot Studio"),
        }
    data_url = "data:" + mime_type + ";base64," + base64.b64encode(image_bytes).decode("ascii")
    client = OpenAI(**kwargs)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "Inspect the supplied screenshot and return only the requested structured annotation plan. Do not invent or alter screenshot content."},
            {"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
            ]},
        ],
        temperature=0.1,
        max_tokens=ANNOTATION_MAX_OUTPUT_TOKENS,
    )
    return (response.choices[0].message.content or "").strip()


def complete_image_for_task(task: str, configs: dict, prompt: str,
                            image_bytes: bytes, mime_type: str = "image/png",
                            preferred_provider: str = "openrouter",
                            task_routes: dict | None = None,
                            timeout: float = 120.0) -> tuple[str, str, str]:
    """Try configured pretrained vision models in order, then configured providers."""
    # The screenshot annotation schema must reach every provider. Previously
    # screenshot_studio referenced its system instructions, but this router
    # sent only a generic system message, so models could omit the actions key.
    prompt = """MANDATORY OUTPUT CONTRACT: Inspect the attached screenshot and follow the user's annotation request. Return exactly one valid JSON object, with no Markdown fences or prose, using this structure:
{"actions":[{"type":"arrow|circle|bracket|number|rectangle|underline|highlight|freehand","points":[[0.1,0.2],[0.3,0.4]],"box":[0.1,0.2,0.3,0.4],"label":"optional","number":"optional","style":"solid|handdrawn|circled|plain|curly","side":"left|right","color":"#E51B23","width":0.006}],"notes":"brief ambiguity note"}
The top-level "actions" key is REQUIRED and must always be an array, including when empty. Use normalized coordinates from 0 to 1, origin at top-left. Use points for arrows, underlines and freehand marks; use box [left,top,width,height] for circles, brackets, rectangles and highlights; for number use points with one center point and a number string. Only mark targets actually visible in the image. Do not guess positions or invent controls. Follow the user's requested mark types and order. Keep to 18 actions maximum. If a target is unclear, omit that mark and explain in notes.

USER REQUEST AND SCREENSHOT DETAILS:\n""" + prompt
    route_value = (task_routes or {}).get(task)
    if route_value is None:
        route_value = "\n".join(DEFAULT_TASK_ROUTES.get(task, []))

    # Keep user-specified model priority while retaining the built-in vision
    # pool as fallback. Never substitute an unverified text-only model.
    models = parse_model_pool(route_value)
    for fallback_model in DEFAULT_TASK_ROUTES.get(task, []):
        if fallback_model not in models:
            models.append(fallback_model)

    openrouter_cfg = configs.get("openrouter") or {}
    if configured_key("openrouter", openrouter_cfg.get("api_key")) and not models:
        configured_model = str(openrouter_cfg.get("model", "")).strip()
        if configured_model:
            models = [configured_model]

    candidates: list[tuple[str, str]] = []
    if configured_key("openrouter", openrouter_cfg.get("api_key")):
        candidates.extend(("openrouter", model) for model in models)

    order = [preferred_provider] + [
        name for name in ("gemini", "openai", "aimlapi", "openrouter")
        if name != preferred_provider
    ]
    for provider in order:
        if provider not in PROVIDER_ENV:
            continue
        cfg = configs.get(provider) or {}
        key = configured_key(provider, cfg.get("api_key"))
        model = str(cfg.get("model", "")).strip()
        # OpenRouter's explicit vision pool is authoritative; do not append
        # the legacy generic model from the former text/research configuration.
        if provider == "openrouter" and models:
            continue
        if key and model and (provider, model) not in candidates:
            candidates.append((provider, model))

    errors = []
    for provider, model in candidates:
        key = configured_key(provider, (configs.get(provider) or {}).get("api_key"))
        try:
            if provider == "gemini":
                from google import genai
                from google.genai import types
                client = genai.Client(
                    api_key=key,
                    http_options=types.HttpOptions(timeout=int(timeout * 1000)),
                )
                response = client.models.generate_content(
                    model=model,
                    contents=[prompt, types.Part.from_bytes(data=image_bytes, mime_type=mime_type)],
                    config=types.GenerateContentConfig(
                        temperature=0.1,
                        max_output_tokens=ANNOTATION_MAX_OUTPUT_TOKENS,
                    ),
                )
                result = (response.text or "").strip()
            else:
                result = _openai_compatible_image(
                    provider, key, model, prompt, image_bytes, mime_type, timeout
                )
            if result:
                return result, provider, model
            errors.append(f"{provider} {model}: empty response")
        except Exception as exc:
            errors.append(f"{provider} {model}: {str(exc)[:500]}")

    detail = "; ".join(errors[:8]) if errors else "No configured vision-capable model is available."
    raise AIUnavailable("No configured multimodal model completed the screenshot request. " + detail)
