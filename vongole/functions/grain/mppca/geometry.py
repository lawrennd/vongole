"""Display geometry for topic local planes (CIP-0005)."""

from __future__ import annotations

from typing import Any, Optional, Sequence

import numpy as np

from ..transitions.helpers import (
    as_embedding_matrix as _as_embedding_matrix,
    topic_keys,
)
from .ppca import fit_weighted_ppca, weighted_leading_ppca
from .types import as_fit_dict

def component_local_plane(
    X: np.ndarray,
    weights: np.ndarray,
    component_fit: dict | None,
    *,
    q_viz: int = 2,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int] | None:
    """Return ``(mu, U, scales, q_model)`` for a Bishop–Tipping local plane.

    ``U`` is ``(d, q_viz)`` orthonormal. ``scales`` are semi-axis lengths in
    that plane (``sqrt(lambda)`` along each column of ``U``). Prefer the
    fitted component's ``U_q``; pad with weighted SVD if model ``q < q_viz``.
    """
    X = _as_embedding_matrix(X)
    w = np.asarray(weights, float).ravel()
    if X.ndim != 2 or w.shape[0] != X.shape[0] or float(w.sum()) <= 0:
        return None
    mu = None
    U_model = None
    lam_model = None
    q_model = 0
    if component_fit is not None:
        mu = np.asarray(component_fit.get("mu"), float).ravel()
        U_model = np.asarray(component_fit.get("U_q"), float)
        lam_model = np.asarray(component_fit.get("lambdas_q"), float).ravel()
        q_model = int(
            component_fit.get(
                "q", U_model.shape[1] if U_model.ndim == 2 else 0
            )
        )
        if mu.shape[0] != X.shape[1]:
            mu = None
            U_model = None
            lam_model = None
            q_model = 0
    if mu is None:
        mu = (w[:, None] * X).sum(axis=0) / float(w.sum())
    Xc = X - mu
    need = int(q_viz)
    cols: list[np.ndarray] = []
    lams: list[float] = []
    if U_model is not None and U_model.ndim == 2 and U_model.shape[0] == X.shape[1]:
        for j in range(min(U_model.shape[1], need)):
            cols.append(U_model[:, j])
            if lam_model is not None and j < len(lam_model):
                lams.append(float(max(lam_model[j], 0.0)))
            else:
                lams.append(0.0)
    if len(cols) < need:
        sw = np.sqrt(np.clip(w, 0.0, None))
        Xw = np.nan_to_num(
            sw[:, None] * Xc, nan=0.0, posinf=0.0, neginf=0.0
        )
        w_sum = float(w.sum())
        try:
            U_pad, eig = weighted_leading_ppca(
                Xw,
                w_sum,
                sigma2=float("inf"),
                max_q=need,
                q_min=need,
                seed=0,
            )
        except np.linalg.LinAlgError:
            U_pad = np.zeros((X.shape[1], 0))
            eig = np.zeros(0)
        for i in range(U_pad.shape[1]):
            if len(cols) >= need:
                break
            v = U_pad[:, i].astype(float)
            if any(abs(float(np.dot(v, c))) > 0.99 for c in cols):
                continue
            cols.append(v)
            lams.append(float(max(eig[i], 0.0)) if i < len(eig) else 0.0)
    if not cols:
        return None
    while len(cols) < need:
        cols.append(np.zeros(X.shape[1]))
        lams.append(0.0)
    U = np.column_stack(cols[:need])
    Q, _ = np.linalg.qr(U)
    sw = np.sqrt(np.clip(w, 0.0, None))
    Xw = sw[:, None] * Xc
    scales = np.zeros(need, dtype=float)
    w_sum = float(w.sum())
    for j in range(need):
        proj = Xw @ Q[:, j]
        var = float((proj ** 2).sum() / w_sum) if w_sum > 0 else 0.0
        if j < len(lams) and lams[j] > 0 and U_model is not None and j < U_model.shape[1]:
            if abs(float(np.dot(Q[:, j], U_model[:, j]))) > 0.9:
                var = max(var, lams[j])
        scales[j] = float(np.sqrt(max(var, 0.0)))
    return mu, Q[:, :need], scales, q_model

def rebuild_uq_by_topic(
    embeddings: np.ndarray,
    responsibilities: np.ndarray,
    *,
    phrases: Sequence[Any] | None = None,
    sigma2: float | None = None,
    component_fits: Sequence[dict] | None = None,
    topic_prefix: str = "T",
) -> dict[str, dict[str, Any]]:
    """Build ``{Tj: local_uq_plotly_spec(...)}`` for every component."""
    from ..topic_figures import local_uq_plotly_spec

    R = np.asarray(responsibilities, float)
    keys = topic_keys(R.shape[1], prefix=topic_prefix)
    out: dict[str, dict[str, Any]] = {}
    for j, key in enumerate(keys):
        spec = local_uq_plotly_spec(
            embeddings,
            R,
            focus=j,
            component_fits=component_fits,
            phrases=phrases,
            sigma2=sigma2,
            title=f"Focus {key} — local U_q (Bishop–Tipping)",
            topic_prefix=topic_prefix,
        )
        if spec is not None:
            out[key] = spec
    return out
