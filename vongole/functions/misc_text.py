"""Misc text helpers (CIP-0003): comment extraction and identity."""

from __future__ import annotations

import re
from typing import Any


_COMMENT_RE = re.compile(
    r"""
    \[([^\[]*?)\]\{\.comment-start
    \s+id="(\d+)"
    \s+author="(.*?)"
    \s+date="(.*?)"\}
    (.*?)
    \[\]\{\.comment-end\s+id="\2"\}
    """,
    re.DOTALL | re.VERBOSE,
)

def comment_list(text: str) -> tuple:
    """Extract pandoc-style comment spans from ``text``.

    Returns
    -------
    tuple
        ``(comments, comment_ids, authors, dates, starts, finishes, highlight_texts)``
    """
    if text is None:
        text = ""
    starts: list[int] = []
    finishes: list[int] = []
    comments: list[str] = []
    comment_ids: list[str] = []
    authors: list[str] = []
    dates: list[str] = []
    highlight_texts: list[str] = []
    for match in _COMMENT_RE.finditer(str(text)):
        start, finish = match.span()
        comment, comment_id, author, date, highlight_text = match.groups()
        starts.append(start)
        finishes.append(finish)
        comments.append(comment)
        comment_ids.append(comment_id)
        authors.append(author)
        dates.append(date)
        highlight_texts.append(highlight_text)
    return comments, comment_ids, authors, dates, starts, finishes, highlight_texts


def identity(value: Any) -> Any:
    """Return ``value`` unchanged (explicit no-op for YAML pipelines)."""
    return value
