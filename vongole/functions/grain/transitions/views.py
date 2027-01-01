"""Derived views over TopicCatalogue (CIP-0005 Phase 2).

Views are pure functions of catalogue state (+ embeddings for planes).
They are never stored as authoritative catalogue fields.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import numpy as np

from ..mppca.geometry import rebuild_uq_by_topic
from ..mppca.ppca import DEFAULT_TOPIC_SIGMA2
from .helpers import as_embedding_matrix, format_topic_tree_markdown
from .types import TopicCatalogue

# PlaneSpec is today's Plotly local-UQ dict until a narrower typed record lands.
PlaneSpec = dict[str, Any]


def topic_tree_markdown(
    cat: TopicCatalogue,
    *,
    mass_threshold: float = 0.05,
) -> str:
    """Genealogy tree + soft-association table for ``cat``."""
    return format_topic_tree_markdown(
        list(cat.keys),
        dict(cat.labels),
        dict(cat.parent),
        cat.focus,
        responsibilities=cat.responsibilities,
        mass_threshold=float(mass_threshold),
    )


def topic_local_planes(
    cat: TopicCatalogue,
    X: np.ndarray,
    sigma2: float = DEFAULT_TOPIC_SIGMA2,
    *,
    phrases: list[str] | None = None,
    component_fits: list[dict] | None = None,
) -> Mapping[str, PlaneSpec]:
    """Per-topic local UQ plane specs keyed by catalogue topic key."""
    X = as_embedding_matrix(X)
    return rebuild_uq_by_topic(
        X,
        cat.responsibilities,
        phrases=phrases,
        sigma2=float(sigma2),
        component_fits=component_fits,
    )
