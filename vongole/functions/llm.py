"""Generic LLM free functions (CIP-0003 Wave D; ``vongole[llm]``).

Bodies take an injectable ``complete`` callable so tests can use recorded
responses without a live network. Default ``complete`` uses the optional
``openai`` client when ``vongole[llm]`` is installed.
"""

from __future__ import annotations

import os
import threading
from typing import Any, Callable, Optional, Sequence

_PLACEHOLDER_API_KEYS = frozenset({
    "",
    "REPLACE_ME",
    "your-openai-api-key-here",
    "your-openai-key-here",
    "your-key-here",
})

try:
    from dotenv import find_dotenv, load_dotenv

    if os.environ.get("OPENAI_API_KEY", "").strip() in _PLACEHOLDER_API_KEYS:
        os.environ.pop("OPENAI_API_KEY", None)
    _loaded_dotenv = False
    try:
        _dotenv_path = find_dotenv(usecwd=True, raise_error_if_not_found=False)
        if _dotenv_path:
            load_dotenv(dotenv_path=_dotenv_path, verbose=False)
            _loaded_dotenv = True
    except OSError:
        pass
    if not _loaded_dotenv:
        _home_env = os.path.join(os.path.expanduser("~"), ".env")
        if os.path.isfile(_home_env):
            try:
                load_dotenv(dotenv_path=_home_env, verbose=False)
            except OSError:
                pass
except ImportError:
    pass

type CompleteFn = Callable[..., str]

_CLIENT_ENV = ("OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID")
_client_lock = threading.Lock()
_client_cache: tuple[tuple[Optional[str], ...], Any] | None = None


def _openai_client(caller: str, injectable: str) -> Any:
    """Return the process-wide ``OpenAI`` client for the current environment.

    One client (and its connection pool) serves every thread; a change to any
    variable in ``_CLIENT_ENV`` builds a fresh client. Superseded clients are not
    closed because other threads may still be using them.
    """
    global _client_cache
    key = tuple(os.environ.get(name) for name in _CLIENT_ENV)
    cached = _client_cache
    if cached is not None and cached[0] == key:
        return cached[1]
    with _client_lock:
        if _client_cache is not None and _client_cache[0] == key:
            return _client_cache[1]
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                f"{caller}: install vongole[llm] (pip install 'vongole[llm]') "
                f"or inject a {injectable} callable."
            ) from exc
        client = OpenAI()
        _client_cache = (key, client)
        return client


def _default_complete(
    prompt: str,
    *,
    model: str = "gpt-4o-mini",
    temperature: float = 0.7,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None,
    **kwargs: Any,
) -> str:
    client = _openai_client("llm_* helpers", "complete=")
    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    resp = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        **kwargs,
    )
    return resp.choices[0].message.content or ""


def llm_complete(
    text: str,
    model: str = "gpt-4o-mini",
    temperature: float = 0.7,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None,
    complete: Optional[CompleteFn] = None,
    **kwargs: Any,
) -> str:
    """General-purpose LLM completion over ``text``."""
    fn = complete or _default_complete
    return fn(
        text,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        system_prompt=system_prompt,
        **kwargs,
    )


def llm_summarise(
    text: str,
    model: str = "gpt-4o-mini",
    temperature: float = 0.3,
    max_tokens: int = 150,
    system_prompt: Optional[str] = None,
    complete: Optional[CompleteFn] = None,
    **kwargs: Any,
) -> str:
    """Summarise ``text`` via LLM."""
    if system_prompt is None:
        system_prompt = (
            "You are an expert at summarising text concisely while preserving "
            "key information. Provide a clear, factual summary."
        )
    prompt = f"Summarise the following text:\n\n{text}"
    return llm_complete(
        prompt,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        system_prompt=system_prompt,
        complete=complete,
        **kwargs,
    )


def llm_extract(
    text: str,
    extraction_type: str,
    model: str = "gpt-4o-mini",
    temperature: float = 0.2,
    system_prompt: Optional[str] = None,
    complete: Optional[CompleteFn] = None,
    **kwargs: Any,
) -> str:
    """Extract ``extraction_type`` from ``text`` via LLM."""
    if system_prompt is None:
        system_prompt = (
            "You are an expert at extracting structured information from text. "
            "Provide clear, factual extraction."
        )
    prompt = f"Extract {extraction_type} from the following text:\n\n{text}"
    return llm_complete(
        prompt,
        model=model,
        temperature=temperature,
        system_prompt=system_prompt,
        complete=complete,
        **kwargs,
    )


def llm_classify(
    text: str,
    categories: Sequence[str],
    model: str = "gpt-4o-mini",
    temperature: float = 0.1,
    system_prompt: Optional[str] = None,
    complete: Optional[CompleteFn] = None,
    **kwargs: Any,
) -> str:
    """Classify ``text`` into one of ``categories``."""
    cats = ", ".join(categories)
    if system_prompt is None:
        system_prompt = (
            "You are a careful classifier. Reply with exactly one category "
            f"from this list: {cats}."
        )
    prompt = f"Classify the following text into one category ({cats}):\n\n{text}"
    return llm_complete(
        prompt,
        model=model,
        temperature=temperature,
        system_prompt=system_prompt,
        complete=complete,
        **kwargs,
    )


def llm_chat(
    messages: Sequence[dict[str, str]],
    model: str = "gpt-4o-mini",
    temperature: float = 0.7,
    complete: Optional[CompleteFn] = None,
    **kwargs: Any,
) -> str:
    """Chat completion over an explicit message list.

    ``complete`` receives a single string prompt formed by joining messages;
    inject a richer client via ``complete`` when needed.
    """
    parts = [f"{m.get('role', 'user')}: {m.get('content', '')}" for m in messages]
    prompt = "\n".join(parts)
    return llm_complete(
        prompt,
        model=model,
        temperature=temperature,
        complete=complete,
        **kwargs,
    )


type EmbedFn = Callable[..., list[list[float]]]


def llm_embed(
    texts: Sequence[str] | str,
    model: str = "text-embedding-3-small",
    embed: Optional[EmbedFn] = None,
    **kwargs: Any,
) -> list[list[float]]:
    """Embed text(s); requires ``vongole[llm]`` / openai unless ``embed=`` is set."""
    payload = [texts] if isinstance(texts, str) else list(texts)
    if embed is not None:
        return embed(payload, model=model, **kwargs)
    client = _openai_client("llm_embed", "embed=")
    resp = client.embeddings.create(model=model, input=payload, **kwargs)
    return [item.embedding for item in resp.data]


def __getattr__(name: str) -> Any:
    # CIP-0008: llm_embed_extraction_phrases moved to ``phrases`` (phrase-dict
    # contract). Lazy re-export avoids a circular import (phrases imports llm).
    if name == "llm_embed_extraction_phrases":
        from .phrases import llm_embed_extraction_phrases

        return llm_embed_extraction_phrases
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def llm_classify_grounds(
    text: str,
    grounds: Sequence[str],
    model: str = "gpt-4o-mini",
    complete: Optional[CompleteFn] = None,
    **kwargs: Any,
) -> str:
    """Classify text against a list of grounds (free-function port)."""
    return llm_classify(
        text,
        categories=list(grounds),
        model=model,
        complete=complete,
        **kwargs,
    )
