"""What each LLM request used, for a caller that asks.

Providers report the tokens used and the model that answered, but the ``llm_*``
functions return only text or vectors. Open :func:`collect_llm_usage` around a call to
get the rest::

    with collect_llm_usage() as usage:
        reply = llm_complete("Hello")
    usage[0].input_tokens

Records hold no prompt, reply or key.
"""

from __future__ import annotations

import contextlib
import contextvars
from collections.abc import Generator
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class LLMUsage:
    """What one request used. ``None`` means that the provider did not say.

    :param kind: ``"completion"`` or ``"embedding"``.
    :param model: Model that was asked for.
    :param model_version: Model that the provider says answered.
    :param input_tokens: Tokens sent.
    :param output_tokens: Tokens generated. Embeddings generate none to report.
    """

    kind: Literal["completion", "embedding"]
    model: str
    model_version: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


_collectors: contextvars.ContextVar[tuple[list[LLMUsage], ...]] = (
    contextvars.ContextVar("vongole_llm_usage_collectors", default=())
)


@contextlib.contextmanager
def collect_llm_usage() -> Generator[list[LLMUsage]]:
    """Collect a record for each successful LLM request made inside the block.

    Retries that the provider refused are not recorded. If blocks are nested, each gets
    the record, so add up only one of them.

    Open the block on the thread that calls the function. Python does not pass it on to
    threads that you start inside it, unless you run them in a copy of the context
    (:func:`contextvars.copy_context`). vongole does this for its own threads.
    """
    usage: list[LLMUsage] = []
    token = _collectors.set((*_collectors.get(), usage))
    try:
        yield usage
    finally:
        _collectors.reset(token)


def record_llm_usage(usage: LLMUsage) -> None:
    """Add a record to every open block; do nothing if there is none.

    For an injected ``complete=`` or ``embed=`` that knows what it used.
    """
    for collector in _collectors.get():
        collector.append(usage)
