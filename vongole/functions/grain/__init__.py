"""Subject grain / VQ free functions (CIP-0003 Wave E)."""

from .fit import subject_grain_fit, subject_grain_reset
from .mppca import (
    subject_grain_confirm_split,
    subject_grain_propose_split,
    subject_grain_seed_fit,
    subject_grain_undo_split,
)
from .ppca_walk import ppca_coverage_walk
from .vq import expand_vq_responsibilities, subject_vq_fit, vq_walk_figure

__all__ = [
    "expand_vq_responsibilities",
    "ppca_coverage_walk",
    "subject_grain_confirm_split",
    "subject_grain_fit",
    "subject_grain_propose_split",
    "subject_grain_reset",
    "subject_grain_seed_fit",
    "subject_grain_undo_split",
    "subject_vq_fit",
    "vq_walk_figure",
]
