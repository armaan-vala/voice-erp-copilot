"""Groq LLM wrapper — one place to talk to the model."""

import json
import time

from groq import Groq

from app.config import settings

_client: Groq | None = None
_MAX_RETRIES = 3


def client() -> Groq:
    global _client
    if _client is None:
        if not settings.groq_api_key:
            raise RuntimeError("GROQ_API_KEY missing in .env")
        _client = Groq(api_key=settings.groq_api_key)
    return _client


def chat(messages: list[dict], temperature: float = 0.0, json_mode: bool = False) -> str:
    """Single chat completion -> returns the assistant text. Retries transient errors."""
    kwargs = {
        "model": settings.groq_model,
        "messages": messages,
        "temperature": temperature,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    last_err = None
    for attempt in range(_MAX_RETRIES):
        try:
            resp = client().chat.completions.create(**kwargs)
            return resp.choices[0].message.content
        except Exception as e:  # noqa: BLE001  (rate limit / timeout / transient 5xx)
            last_err = e
            msg = str(e).lower()
            transient = any(k in msg for k in ("rate", "429", "timeout", "503", "502", "overload"))
            if attempt < _MAX_RETRIES - 1 and transient:
                time.sleep(2 * (attempt + 1))   # 2s, 4s backoff
                continue
            raise
    raise last_err  # pragma: no cover


def chat_json(messages: list[dict], temperature: float = 0.0) -> dict:
    """Chat completion expecting a JSON object back."""
    raw = chat(messages, temperature=temperature, json_mode=True)
    return json.loads(raw)


def chat_stream(messages: list[dict], temperature: float = 0.2):
    """Streaming chat completion -> yields text deltas as they arrive (ChatGPT-style)."""
    last_err = None
    for attempt in range(_MAX_RETRIES):
        try:
            stream = client().chat.completions.create(
                model=settings.groq_model,
                messages=messages,
                temperature=temperature,
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
            return
        except Exception as e:  # noqa: BLE001
            last_err = e
            msg = str(e).lower()
            transient = any(k in msg for k in ("rate", "429", "timeout", "503", "502", "overload"))
            if attempt < _MAX_RETRIES - 1 and transient:
                time.sleep(2 * (attempt + 1))
                continue
            raise
    raise last_err  # pragma: no cover
