"""Shim: catalogue helpers live under ``transitions.helpers`` (CIP-0005).

``TopicCatalogue`` (typed state) stays in ``transitions.types``. This module
re-exports shared numeric / Markdown helpers so existing
``from vongole.functions.grain.catalogue import …`` call sites keep working.
"""

from __future__ import annotations

from .transitions.helpers import (
    _as_embedding_matrix,
    _phrase_list,
    _responsibilities_present,
    _topic_parent_map,
    as_embedding_matrix,
    format_topic_tree_markdown,
    l2_normalize_rows,
    one_hot_from_labels,
    phrase_list,
    responsibilities_present,
    topic_keys,
    topic_parent_map,
)

__all__ = [
    "as_embedding_matrix",
    "format_topic_tree_markdown",
    "l2_normalize_rows",
    "one_hot_from_labels",
    "phrase_list",
    "responsibilities_present",
    "topic_keys",
    "topic_parent_map",
]
