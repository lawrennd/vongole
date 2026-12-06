"""Mixture of probabilistic PCA package (CIP-0005 Phase 1 split).

Subject callables re-exported here keep ``__module__`` /
``vongole.functions.grain.mppca`` and short ``__qualname__`` so CIP-0004
stored evidence identity matches the pre-split surface until Phase 2
regenerates ``seeds.json``.
"""

from __future__ import annotations

from ..transitions.helpers import format_topic_tree_markdown, topic_keys
from .diagnostics import (
    example_phrases_for_soft_topics,
    mppca_topics,
    profile_topic_sigma2,
    responsibilities_to_labels,
    topic_fit_diagnostics,
)
from .em import fit_from_responsibilities, mppca_fit
from .geometry import component_local_plane, rebuild_uq_by_topic
from .ppca import (
    DEFAULT_MAX_Q,
    DEFAULT_TOPIC_SIGMA2,
    DEFAULT_TOPIC_SIGMA2_GRID,
    DENSE_CHEAP_SIDE_MAX,
    fit_weighted_ppca,
    log_likelihood_ppca,
    weighted_leading_ppca,
)
from .split import propose_split
from . import subjects as _subjects
from .types import MPPCAFit, PPCAComponent

# Preserve pre-split implementation identity for stored L1 evidence.
subject_grain_seed_fit = _subjects.subject_grain_seed_fit
subject_grain_propose_split = _subjects.subject_grain_propose_split
subject_grain_confirm_split = _subjects.subject_grain_confirm_split
subject_grain_undo_split = _subjects.subject_grain_undo_split
for _fn in (
    subject_grain_seed_fit,
    subject_grain_propose_split,
    subject_grain_confirm_split,
    subject_grain_undo_split,
):
    _fn.__module__ = __name__
    _fn.__qualname__ = _fn.__name__
del _fn

__all__ = [
    "DEFAULT_TOPIC_SIGMA2",
    "DEFAULT_TOPIC_SIGMA2_GRID",
    "DEFAULT_MAX_Q",
    "DENSE_CHEAP_SIDE_MAX",
    "MPPCAFit",
    "PPCAComponent",
    "log_likelihood_ppca",
    "fit_weighted_ppca",
    "weighted_leading_ppca",
    "mppca_fit",
    "fit_from_responsibilities",
    "propose_split",
    "rebuild_uq_by_topic",
    "subject_grain_propose_split",
    "subject_grain_confirm_split",
    "subject_grain_undo_split",
    "subject_grain_seed_fit",
    "format_topic_tree_markdown",
    "topic_fit_diagnostics",
    "profile_topic_sigma2",
    "responsibilities_to_labels",
    "example_phrases_for_soft_topics",
    "mppca_topics",
    "component_local_plane",
    "topic_keys",
]
