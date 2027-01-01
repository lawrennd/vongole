"""Simple text assessment helpers (stdlib; no spaCy / vongole[nlp])."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)


def word_count(text: str) -> int:
    """Count word-like tokens in ``text`` (stdlib; punctuation ignored)."""
    if text is None:
        return 0
    return len(_WORD_RE.findall(str(text)))


def paragraph_split(text: str, sep: str = "\n\n") -> list[str]:
    """Split ``text`` on ``sep`` into paragraphs."""
    if text is None:
        return []
    return str(text).split(sep)


def return_longest(lst: Sequence[Any]) -> Any:
    """Return the longest item in a sequence (by ``len``)."""
    if not lst:
        raise ValueError("return_longest requires a non-empty sequence")
    return max(lst, key=len)


def return_shortest(lst: Sequence[Any]) -> Any:
    """Return the shortest item in a sequence (by ``len``)."""
    if not lst:
        raise ValueError("return_shortest requires a non-empty sequence")
    return min(lst, key=len)


def list_lengths(lst: Sequence[Any]) -> list[int]:
    """Return ``len`` of each item in ``lst``."""
    return [len(item) for item in lst]
