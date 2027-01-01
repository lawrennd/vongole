"""Generic LLM free functions (CIP-0003 Wave D; ``vongole[llm]``).

Bodies take an injectable ``complete`` callable so tests can use recorded
responses without a live network. Default ``complete`` uses the optional
``openai`` client when ``vongole[llm]`` is installed.

Requests made with the default client report what they used to
:func:`vongole.usage.collect_llm_usage`.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any, Literal

from vongole.usage import LLMUsage, record_llm_usage

logger = logging.getLogger(__name__)

# TPM 429s often advertise a few milliseconds; wait at least the backoff
# so the next call does not immediately refill the same window.
_EMBED_RETRY_ATTEMPTS = 8
_EMBED_RETRY_BACKOFF = 2.0
_EMBED_RETRY_WAIT_RE = re.compile(
    r"try again in\s+([0-9]*\.?[0-9]+)\s*(ms|s|seconds?)?",
    re.IGNORECASE,
)

_PLACEHOLDER_API_KEYS = frozenset(
    {
        "",
        "REPLACE_ME",
        "your-openai-api-key-here",
        "your-openai-key-here",
        "your-key-here",
    }
)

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

_CLIENT_ENV = (
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "OPENAI_ORG_ID",
    "OPENAI_PROJECT_ID",
)
_client_lock = threading.Lock()
_client_cache: tuple[tuple[str | None, ...], Any] | None = None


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


def _record_usage(
    kind: Literal["completion", "embedding"], model: str, response: Any
) -> None:
    """Report what ``response`` says it used. Anything it does not say is ``None``."""
    usage = getattr(response, "usage", None)

    def tokens(name: str) -> int | None:
        value = getattr(usage, name, None)
        return value if type(value) is int else None

    version = getattr(response, "model", None)
    record_llm_usage(
        LLMUsage(
            kind=kind,
            model=model,
            model_version=version if isinstance(version, str) and version else None,
            input_tokens=tokens("prompt_tokens"),
            output_tokens=tokens("completion_tokens"),
        )
    )


def _default_complete(
    prompt: str,
    *,
    model: str = "gpt-4o-mini",
    temperature: float = 0.7,
    max_tokens: int | None = None,
    system_prompt: str | None = None,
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
    # Before reading the reply, which may fail after the request has been paid for.
    _record_usage("completion", model, resp)
    return resp.choices[0].message.content or ""


def llm_complete(
    text: str,
    model: str = "gpt-4o-mini",
    temperature: float = 0.7,
    max_tokens: int | None = None,
    system_prompt: str | None = None,
    complete: CompleteFn | None = None,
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
    system_prompt: str | None = None,
    complete: CompleteFn | None = None,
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
    system_prompt: str | None = None,
    complete: CompleteFn | None = None,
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
    system_prompt: str | None = None,
    complete: CompleteFn | None = None,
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
    complete: CompleteFn | None = None,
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


def _embed_error_is_retryable(exc: BaseException) -> bool:
    """Whether a failed OpenAI embed call may succeed if repeated.

    Covers what the client itself would retry (connection errors, timeouts,
    408, 409, 429 and 5xx), because its own retries are off for this call.
    Exhausted quota is also a 429, but waiting does not clear it.
    """
    import openai

    if isinstance(exc, openai.APIConnectionError):  # includes APITimeoutError
        return True
    if not isinstance(exc, openai.APIStatusError):
        return False
    if "insufficient_quota" in (exc.code, exc.type):
        return False
    return exc.status_code in (408, 409, 429) or exc.status_code >= 500


def _embed_retry_wait(exc: BaseException, fallback: float) -> float:
    """Seconds to wait after a retryable embed error.

    Prefer ``Retry-After``, then the ``try again in 12ms`` hint, but never
    wait less than ``fallback``. Cap at 60s so a bad header cannot stall a run.
    """
    wait = float(fallback)
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) or {}
    retry_after = None
    if hasattr(headers, "get"):
        retry_after = headers.get("retry-after") or headers.get("Retry-After")
    if retry_after is not None:
        try:
            wait = max(wait, float(retry_after))
        except (TypeError, ValueError):
            pass
    match = _EMBED_RETRY_WAIT_RE.search(str(exc))
    if match:
        amount = float(match.group(1))
        unit = (match.group(2) or "s").lower()
        hinted = amount / 1000.0 if unit == "ms" else amount
        wait = max(wait, hinted)
    return min(max(wait, 0.05), 60.0)


def _embeddings_create_with_retry(
    client: Any, model: str, payload: list[str], **kwargs: Any
) -> Any:
    # This loop does the retrying: the client's own retries would multiply it.
    client = client.with_options(max_retries=0)
    attempts = _EMBED_RETRY_ATTEMPTS
    for attempt in range(attempts):
        try:
            return client.embeddings.create(model=model, input=payload, **kwargs)
        except Exception as exc:
            if attempt >= attempts - 1 or not _embed_error_is_retryable(exc):
                raise
            wait = _embed_retry_wait(exc, fallback=_EMBED_RETRY_BACKOFF**attempt)
            logger.warning(
                "Embedding call failed (%s/%s): %s; retrying in %.2fs",
                attempt + 1,
                attempts,
                exc,
                wait,
            )
            time.sleep(wait)
    raise RuntimeError("embedding retry loop exited without a response")


def llm_embed(
    texts: Sequence[str] | str,
    model: str = "text-embedding-3-small",
    embed: EmbedFn | None = None,
    **kwargs: Any,
) -> list[list[float]]:
    """Embed text(s); requires ``vongole[llm]`` / openai unless ``embed=`` is set."""
    payload = [texts] if isinstance(texts, str) else list(texts)
    if embed is not None:
        return embed(payload, model=model, **kwargs)
    client = _openai_client("llm_embed", "embed=")
    resp = _embeddings_create_with_retry(client, model, payload, **kwargs)
    _record_usage("embedding", model, resp)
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
    complete: CompleteFn | None = None,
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
