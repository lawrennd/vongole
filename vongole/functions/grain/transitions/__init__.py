"""Grain catalogue transitions (CIP-0005 Phase 2 Layer 2).

Preferred home for catalogue *helpers* is ``helpers``; typed state is
``TopicCatalogue`` in ``types``. Ops and plane views import MPPCA, so they
are lazy-loaded via ``__getattr__`` to avoid cycles with ``fit`` /
``catalogue`` shim imports.
"""

from __future__ import annotations

from typing import Any

from .helpers import (
    as_embedding_matrix,
    format_topic_tree_markdown,
    l2_normalize_rows,
    one_hot_from_labels,
    phrase_list,
    responsibilities_present,
    topic_keys,
    topic_parent_map,
)
from .types import SplitProposal, TopicCatalogue

__all__ = [
    "TopicCatalogue",
    "SplitProposal",
    "PlaneSpec",
    "grain_seed",
    "grain_propose_split",
    "grain_confirm",
    "grain_undo",
    "grain_relabel",
    "topic_tree_markdown",
    "topic_local_planes",
    "as_embedding_matrix",
    "format_topic_tree_markdown",
    "l2_normalize_rows",
    "one_hot_from_labels",
    "phrase_list",
    "responsibilities_present",
    "topic_keys",
    "topic_parent_map",
]

_LAZY = frozenset(
    {
        "PlaneSpec",
        "grain_seed",
        "grain_propose_split",
        "grain_confirm",
        "grain_undo",
        "grain_relabel",
        "topic_tree_markdown",
        "topic_local_planes",
    }
)


def __getattr__(name: str) -> Any:
    if name in {"PlaneSpec", "topic_tree_markdown", "topic_local_planes"}:
        from . import views as _views

        return getattr(_views, name)
    if name in {
        "grain_seed",
        "grain_propose_split",
        "grain_confirm",
        "grain_undo",
        "grain_relabel",
    }:
        from . import ops as _ops

        return getattr(_ops, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
