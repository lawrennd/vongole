"""Propose soft topic splits (CIP-0005)."""

from __future__ import annotations

from typing import Any, Optional

import numpy as np

from ..transitions.helpers import as_embedding_matrix as _as_embedding_matrix

from .diagnostics import topic_fit_diagnostics
from .em import _softmax_rows, fit_from_responsibilities, mppca_fit
from .ppca import log_likelihood_ppca
from .types import as_fit_dict


def _child_mass_balance(child_cols: np.ndarray) -> tuple[float, int]:
    """Return ``(min_fraction, n_map)`` for soft child columns (higher is better)."""
    cols = np.asarray(child_cols, dtype=float)
    sums = cols.sum(axis=0)
    total = float(sums.sum())
    if total <= 0 or cols.shape[1] < 1:
        return 0.0, 0
    min_frac = float(sums.min() / total)
    n_map = int((np.bincount(cols.argmax(axis=1), minlength=cols.shape[1]) > 0).sum())
    return min_frac, n_map


def propose_split(
    X: np.ndarray,
    fit: dict[str, Any],
    topic_id: int,
    *,
    n_children: int = 2,
    seed: int = 0,
    mass_threshold: float = 0.05,
    max_iter: int = 40,
    n_restarts: int = 8,
) -> dict[str, Any]:
    """Split one topic via a local mixture of PPCA on its soft mass.

    Child responsibilities are parent mass × local posterior. Does not call
    an LLM; children are returned as ``dirty`` indices for naming.

    A single k-means seed often collapses the local 2-fit on tightly clustered
    embeddings (one child keeps almost all mass). We try ``n_restarts`` seeds
    and keep the soft split with the best balance. Post-split EM reassignment
    is skipped (``fit_from_responsibilities(..., max_iter=0)``) so a later
    M-step cannot wipe MAP membership off the minority child.
    """
    if n_children < 2:
        raise ValueError(f"n_children must be >= 2, got {n_children}")
    fit = as_fit_dict(fit)
    R = np.asarray(fit["responsibilities"], dtype=float)
    X = np.asarray(X, dtype=float)
    i = int(topic_id)
    k = R.shape[1]
    if i < 0 or i >= k:
        raise ValueError(f"topic_id {i} out of range for k={k}")
    mass = R[:, i]
    mask = mass >= float(mass_threshold)
    if int(mask.sum()) < n_children:
        order = np.argsort(-mass)
        take = max(n_children, min(len(order), max(n_children * 5, n_children)))
        mask = np.zeros(len(mass), dtype=bool)
        mask[order[:take]] = True
    X_sub = X[mask]
    if X_sub.shape[0] < n_children:
        raise ValueError(
            f"not enough mass on topic {i} to split into {n_children} "
            f"(got {X_sub.shape[0]} points)"
        )
    sigma2 = float(fit["sigma2"])
    parent_cf = None
    cfs = fit.get("component_fits") or []
    if 0 <= i < len(cfs):
        parent_cf = dict(cfs[i])

    n_restarts = max(1, int(n_restarts))
    best: dict[str, Any] | None = None
    best_key: tuple[int, float] = (-1, -1.0)
    for r_i in range(n_restarts):
        trial_seed = int(seed) + r_i
        local_trial = as_fit_dict(
            mppca_fit(
                X_sub,
                n_children,
                sigma2=sigma2,
                seed=trial_seed,
                max_iter=max_iter,
            )
        )
        log_lik = np.column_stack(
            [
                log_likelihood_ppca(X, cf, sigma2)
                for cf in local_trial["component_fits"]
            ]
        )
        log_pi = np.log(np.clip(local_trial["pi"], 1e-300, None))
        r_local = _softmax_rows(log_lik + log_pi[None, :])
        child_trial = mass[:, None] * r_local
        min_frac, n_map = _child_mass_balance(child_trial)
        key = (n_map, min_frac)
        if key > best_key:
            best_key = key
            best = {
                "local": local_trial,
                "child_cols": child_trial,
                "seed": trial_seed,
            }
            # Ideal 2-way split is near 0.5; stop early if clearly balanced.
            if n_map >= n_children and min_frac >= 0.35:
                break
    assert best is not None
    local = dict(best["local"])
    child_cols = np.asarray(best["child_cols"], dtype=float)
    chosen_seed = int(best["seed"])

    child_order = np.argsort(-child_cols.sum(axis=0))
    child_cols = child_cols[:, child_order]
    local["component_fits"] = [
        local["component_fits"][int(j)] for j in child_order
    ]
    local["pi"] = np.asarray(local["pi"], float)[child_order]
    if "means" in local:
        local["means"] = np.asarray(local["means"], float)[child_order]
    parts = []
    if i > 0:
        parts.append(R[:, :i])
    parts.append(child_cols)
    if i + 1 < k:
        parts.append(R[:, i + 1 :])
    R_new = np.hstack(parts)
    R_new = R_new / np.clip(R_new.sum(axis=1, keepdims=True), 1e-12, None)
    # Lock soft child mass: refine planes only. Full EM often collapses MAP
    # onto one child even when soft mass is balanced (CIMT / k=1 entry).
    new_fit = as_fit_dict(
        fit_from_responsibilities(X, R_new, sigma2, seed=chosen_seed, max_iter=0)
    )
    R_f = np.asarray(new_fit["responsibilities"], float)
    child_slice = R_f[:, i : i + n_children]
    post_order = np.argsort(-child_slice.sum(axis=0))
    if not np.array_equal(post_order, np.arange(n_children)):
        R_f[:, i : i + n_children] = child_slice[:, post_order]
        new_fit["responsibilities"] = R_f
        cfs2 = list(new_fit.get("component_fits") or [])
        if len(cfs2) >= i + n_children:
            block = [cfs2[i + int(j)] for j in post_order]
            for t, cf in enumerate(block):
                cfs2[i + t] = cf
            new_fit["component_fits"] = cfs2
        if "means" in new_fit and new_fit["means"] is not None:
            means = np.asarray(new_fit["means"], float)
            means[i : i + n_children] = means[i : i + n_children][post_order]
            new_fit["means"] = means
        if "pi" in new_fit and new_fit["pi"] is not None:
            pi = np.asarray(new_fit["pi"], float)
            pi[i : i + n_children] = pi[i : i + n_children][post_order]
            new_fit["pi"] = pi
        child_cols = child_cols[:, post_order]
        local["component_fits"] = [
            local["component_fits"][int(j)] for j in post_order
        ]
        local["pi"] = np.asarray(local["pi"], float)[post_order]
        child_order = child_order[post_order]
    child_ids = list(range(i, i + n_children))
    history_entry = {
        "action": "split",
        "topic": i,
        "children": child_ids,
        "n_children": n_children,
        "child_order_by_mass": [int(j) for j in child_order],
        "kl": 0.0,
        "had_parent_fit": parent_cf is not None,
        "local_seed": chosen_seed,
        "child_mass_min_frac": float(best_key[1]),
    }
    return {
        "fit": new_fit,
        "dirty": child_ids,
        "history_entry": history_entry,
        "local_fit": local,
        "parent_id": i,
        "parent_mass": mass.copy(),
        "parent_component_fit": parent_cf,
        "child_responsibilities": child_cols,
        "kl": 0.0,
    }
