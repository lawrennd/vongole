"""Fit diagnostics and topic summaries (CIP-0005)."""

from __future__ import annotations

import hashlib
from typing import Any, Mapping, Optional, Sequence

import numpy as np

from ..transitions.helpers import as_embedding_matrix as _as_embedding_matrix, phrase_list as _phrase_list

from .em import mppca_fit
from .ppca import DEFAULT_TOPIC_SIGMA2, DEFAULT_TOPIC_SIGMA2_GRID
from .types import MPPCAFit, as_fit_dict

def topic_fit_diagnostics(
    fit: MPPCAFit | Mapping[str, Any],
) -> dict[str, float | int | bool]:
    """Summarise whether an MPPCA fit separated topics or collapsed."""
    R = np.asarray(fit["responsibilities"], dtype=float)
    means = np.asarray(fit["means"], dtype=float)
    k = int(fit.get("k", R.shape[1]))
    labels = np.argmax(R, axis=1)
    map_sizes = np.bincount(labels, minlength=k)
    n_map = int((map_sizes > 0).sum())
    if means.shape[0] >= 2:
        cos = means @ means.T
        np.fill_diagonal(cos, 0.0)
        max_mean_cos = float(cos.max()) if cos.size else 0.0
    else:
        max_mean_cos = 0.0
    # Shannon entropy of each responsibility row
    eps = 1e-12
    ent = -(R * np.log(R + eps)).sum(axis=1)
    q_vals = [int(f.get("q", 0)) for f in fit.get("component_fits", [])]
    # k=1: a single MAP topic is the intended Assess entry, not collapse.
    collapsed = bool(fit.get("collapsed", False)) or (
        (k >= 2 and n_map <= 1) or max_mean_cos > 0.999
    )
    return {
        "n_map": n_map,
        "max_mean_cos": max_mean_cos,
        "mean_max_resp": float(R.max(axis=1).mean()),
        "mean_entropy": float(ent.mean()),
        "mean_q": float(np.mean(q_vals)) if q_vals else 0.0,
        "collapsed": collapsed,
        "sigma2": float(fit["sigma2"]),
    }


def profile_topic_sigma2(
    X: np.ndarray,
    k: int,
    *,
    grid: Optional[Sequence[float]] = None,
    seed: int = 0,
    max_iter: int = 50,
    tol: float = 1e-5,
    n_init: int = 10,
    normalize_means: bool = True,
    min_map_fraction: float = 0.5,
    row_weights: Optional[np.ndarray] = None,
) -> dict[str, Any]:
    r"""Sweep topic σ² and pick the softest floor that does not collapse.

    Topic σ² is profiled once per analysis config, then held fixed. Among
    grid values whose fit keeps enough MAP topics and separated means,
    choose the **largest** σ² (softest / fewest factors).

    Returns
    -------
    dict with ``sigma2``, ``fit`` (full :func:`mppca_fit` at the choice),
    ``curve`` (list of diagnostics per grid point), ``selection``.
    """
    grid_vals = list(grid) if grid is not None else list(DEFAULT_TOPIC_SIGMA2_GRID)
    if not grid_vals:
        raise ValueError("topic σ² grid must be non-empty")
    k = int(k)
    # k=1 (CIP-000A Assess entry): no multi-topic collapse signal — use the
    # package default floor (softest-on-grid would pick ~1.0 and wipe MAP grain).
    if k == 1:
        s2 = float(DEFAULT_TOPIC_SIGMA2)
        fit = mppca_fit(
            X,
            1,
            sigma2=s2,
            seed=seed,
            max_iter=max_iter,
            tol=tol,
            n_init=n_init,
            normalize_means=normalize_means,
            row_weights=row_weights,
        )
        diag = topic_fit_diagnostics(fit)
        return {
            "sigma2": s2,
            "fit": fit,
            "curve": [diag],
            "selection": "k1_default_floor",
            "min_map": 1,
        }

    min_map = max(2, int(np.ceil(min_map_fraction * k)))

    curve: list[dict[str, float | int | bool]] = []
    fits: dict[float, MPPCAFit] = {}
    for s2 in sorted(float(s) for s in grid_vals):
        fit = mppca_fit(
            X,
            k,
            sigma2=s2,
            seed=seed,
            max_iter=max_iter,
            tol=tol,
            n_init=n_init,
            normalize_means=normalize_means,
            row_weights=row_weights,
        )
        diag = topic_fit_diagnostics(fit)
        curve.append(diag)
        fits[s2] = fit

    viable = [
        d
        for d in curve
        if (not d["collapsed"])
        and int(d["n_map"]) >= min_map
        and float(d["max_mean_cos"]) <= 0.99
    ]
    if viable:
        # Softest non-collapsing: largest σ²
        best = max(viable, key=lambda d: float(d["sigma2"]))
        selection = "softest_noncollapse"
    else:
        # Least-bad: most MAP topics, then lowest mean cosine
        best = max(
            curve,
            key=lambda d: (int(d["n_map"]), -float(d["max_mean_cos"])),
        )
        selection = "fallback_least_collapsed"

    s2_star = float(best["sigma2"])
    return {
        "sigma2": s2_star,
        "fit": fits[s2_star],
        "curve": curve,
        "selection": selection,
        "min_map": min_map,
    }


def responsibilities_to_labels(
    responsibilities: np.ndarray,
    *,
    empty_label: int = -1,
) -> np.ndarray:
    """MAP (hard) topic labels from soft responsibilities.

    **Late view only** — for labelling prompts and human tables. Soft
    responsibilities remain the primary stored state.

    Rows that are all-zero or non-finite receive ``empty_label`` (default
    ``-1``) instead of a spurious argmax onto topic 0.
    """
    R = np.asarray(responsibilities, dtype=float)
    if R.ndim != 2:
        raise ValueError(f"responsibilities must be 2-D, got shape {R.shape}")
    finite = np.isfinite(R)
    R = np.where(finite, R, 0.0)
    row_mass = R.sum(axis=1)
    labels = np.argmax(R, axis=1).astype(int)
    labels[row_mass <= 0] = empty_label
    return labels


def example_phrases_for_soft_topics(
    phrases,
    responsibilities: np.ndarray,
    *,
    n_top: int = 12,
    n_sample: int = 6,
    min_responsibility: float | None = None,
    seed: int = 0,
) -> list[dict]:
    """Membership-threshold exemplars per topic for LLM / report harden views.

    A phrase is eligible for topic ``c`` only when its soft responsibility
    ``R[i, c]`` clears ``min_responsibility``. When that argument is ``None``
    (default), the threshold is ``1/k`` — at least uniform mass under ``k``
    topics. Pass an absolute float to override.

    Among eligible phrases, take the highest-mass ones up to ``n_top`` (a
    *cap*, not a fixed count), then optionally sample up to ``n_sample`` more
    from the remainder (deterministic under ``seed``).

    Topics with no eligible phrases — including near-empty components —
    return an empty example list rather than padding with low-mass text.

    This is a **harden view** for labelling boundaries — not a change to
    the soft topic geometry.
    """
    phrases = list(phrases)
    R = np.asarray(responsibilities, dtype=float)
    if R.ndim != 2:
        raise ValueError(f"responsibilities must be 2-D, got shape {R.shape}")
    if len(phrases) != R.shape[0]:
        raise ValueError(
            f"phrases length {len(phrases)} != responsibilities rows {R.shape[0]}"
        )
    n, k = R.shape
    if k <= 0:
        return []
    if min_responsibility is None:
        thr = 1.0 / float(k)
    else:
        thr = float(min_responsibility)
        if thr < 0 or thr > 1:
            raise ValueError(
                f"min_responsibility must be in [0, 1], got {min_responsibility!r}"
            )
    rng = np.random.default_rng(seed)
    units: list[dict] = []
    for c in range(k):
        mass = R[:, c]
        if float(mass.sum()) <= 0:
            units.append({"cluster": c, "examples": [], "key": f"{c}|empty"})
            continue
        eligible = np.flatnonzero(mass >= thr)
        if eligible.size == 0:
            units.append({"cluster": int(c), "examples": [], "key": f"{c}|below_thr"})
            continue
        # Highest responsibility first among phrases that clear the threshold
        order = eligible[np.argsort(-mass[eligible], kind="mergesort")]
        take_top = min(int(n_top), order.size)
        top_idx = order[:take_top]
        examples = [phrases[i] for i in top_idx]
        rest_idx = order[take_top:]
        if n_sample > 0 and rest_idx.size > 0:
            take = min(int(n_sample), rest_idx.size)
            chosen = rng.choice(rest_idx, size=take, replace=False)
            chosen = chosen[np.argsort(-mass[chosen], kind="mergesort")]
            examples.extend(phrases[i] for i in chosen)
        digest = hashlib.sha256(
            "|".join(str(p) for p in examples).encode("utf-8")
        ).hexdigest()
        key = f"{c}|" + digest[:10]
        units.append({"cluster": int(c), "examples": examples, "key": key})
    return units


def mppca_topics(
    X: np.ndarray,
    k: int,
    seed: int,
    *,
    sigma2: Optional[float] = None,
    profile: bool = True,
) -> dict[str, Any]:
    """Fit soft MPPCA topics; return responsibilities, means, and MAP labels.

    By default (``profile=True``, ``sigma2=None``) runs
    :func:`profile_topic_sigma2` once and uses the softest non-collapsing
    floor. Pass an explicit ``sigma2`` to skip profiling.
    """
    if sigma2 is not None:
        fit = mppca_fit(X, k, sigma2=float(sigma2), seed=seed, n_init=10)
        profile_meta: dict[str, Any] = {"selection": "fixed", "curve": []}
    elif profile:
        prof = profile_topic_sigma2(X, k, seed=seed, n_init=10)
        fit = prof["fit"]
        profile_meta = {
            "selection": prof["selection"],
            "curve": prof["curve"],
            "min_map": prof["min_map"],
        }
    else:
        fit = mppca_fit(X, k, sigma2=DEFAULT_TOPIC_SIGMA2, seed=seed, n_init=10)
        profile_meta = {"selection": "default_constant", "curve": []}
    R = np.asarray(fit["responsibilities"], dtype=float)
    means = np.asarray(fit["means"], dtype=float)
    labels = responsibilities_to_labels(R)
    return {
        "responsibilities": R,
        "means": means,
        "labels": labels,
        "sigma2": float(fit["sigma2"]),
        "pi": np.asarray(fit["pi"], dtype=float),
        "collapsed": bool(fit.get("collapsed", False)),
        "sigma2_selection": profile_meta,
        "component_fits": fit.get("component_fits", []),
        "fit": fit,
    }
