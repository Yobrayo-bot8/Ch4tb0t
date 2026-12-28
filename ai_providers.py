"""Optional AI adapters. API keys are read from environment or entered for one session.
No key is written to the research database or Git repository.
"""
from __future__ import annotations
import os

class AIUnavailable(RuntimeError): pass

def complete(provider: str, api_key: str, prompt: str, model: str | None = None,
             system: str = "You are a careful research assistant. Never invent facts or citations.") -> str:
    provider=(provider or "").lower().strip()
    if not api_key: raise AIUnavailable("Add an API key for the selected provider.")
    if provider == "openai":
        try:
            from openai import OpenAI
        except ImportError as e: raise AIUnavailable("Install the openai package.") from e
        client=OpenAI(api_key=api_key)
        response=client.responses.create(
            model=model or os.getenv("OPENAI_MODEL","gpt-4.1-mini"),
            instructions=system, input=prompt
        )
        return response.output_text.strip()
    if provider == "groq":
        try:
            from openai import OpenAI
        except ImportError as e: raise AIUnavailable("Install the openai package.") from e
        client=OpenAI(api_key=api_key,base_url="https://api.groq.com/openai/v1")
        response=client.chat.completions.create(
            model=model or os.getenv("GROQ_MODEL","llama-3.3-70b-versatile"),
            messages=[{"role":"system","content":system},{"role":"user","content":prompt}],
            temperature=0.2
        )
        return (response.choices[0].message.content or "").strip()
    if provider == "gemini":
        try:
            from google import genai
        except ImportError as e: raise AIUnavailable("Install google-genai.") from e
        client=genai.Client(api_key=api_key)
        response=client.models.generate_content(
            model=model or os.getenv("GEMINI_MODEL","gemini-2.5-flash"),
            contents=system+"\n\n"+prompt
        )
        return (response.text or "").strip()
    raise AIUnavailable("Choose Groq or Gemini. OpenAI is not enabled in the zero-cost dashboard.")
