"""Plotly figure stubs for grain/VQ (no plotly dependency).

Assess stores figure specs as plain dicts. Full interactive specs stay in
referia; vongole returns empty / minimal dicts so fits remain L0/L1-testable.
"""

from __future__ import annotations

from typing import Any


def local_uq_plotly_spec(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    return {}


def proposed_split_plotly_spec(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    return {}


def cluster_pca_plotly_spec(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    return {}


def cluster_dendrogram_plotly_spec(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    return {}


def vq_projection_walk_plotly_spec(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    """Return a non-empty frame map so VQ skip-if-fit can detect a prior walk."""
    return {"frames": [], "layout": {}}
