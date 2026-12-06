"""Mixture EM for MPPCA (CIP-0005)."""

from __future__ import annotations

from typing import Any, Optional

import numpy as np

from .._sklearn_compat import KMeans
from ..transitions.helpers import as_embedding_matrix as _as_embedding_matrix

from .ppca import (
    DEFAULT_LL_TOL,
    DEFAULT_TOPIC_SIGMA2,
    _l2_normalize_rows,
    _logsumexp_rows,
    fit_weighted_ppca,
    log_likelihood_ppca,
)
from .types import MPPCAFit

def _ll_converged(
    ll: float, prev: Optional[float], n: int, ll_tol: float
) -> bool:
    if prev is None or ll_tol <= 0 or n <= 0:
        return False
    if not (np.isfinite(ll) and np.isfinite(prev)):
        return False
    return abs(ll - prev) / float(n) < ll_tol


def _softmax_rows(log_joint: np.ndarray) -> np.ndarray:
    shifted = log_joint - log_joint.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def mppca_fit(
    X: np.ndarray,
    k: int,
    *,
    sigma2: float = DEFAULT_TOPIC_SIGMA2,
    seed: int = 0,
    max_iter: int = 50,
    tol: float = 1e-5,
    ll_tol: float = DEFAULT_LL_TOL,
    n_init: int = 1,
    max_q: Optional[int] = None,
    algorithm: str = "auto",
    normalize_means: bool = True,
    row_weights: Optional[np.ndarray] = None,
    collect_ll_history: bool = False,
) -> MPPCAFit:
    """Fit a mixture of PPCA components (k-means init, fixed shared σ²).

    Parameters
    ----------
    X :
        ``(n, d)`` phrase embeddings (typically already L2-normalised).
    k :
        Number of topic components.
    sigma2 :
        Shared topic noise floor (fixed for this run).
    seed :
        K-means / reproducibility seed.
    max_iter :
        Maximum EM iterations after initialisation.
    tol :
        Stop when max absolute change in responsibilities falls below this.
    ll_tol :
        Also stop when ``|Δℓ| / n`` of the E-step joint log-likelihood
        falls below this (no extra data pass).
    n_init :
        Passed to sklearn ``KMeans`` when ``k >= 2``. Ignored for ``k=1``.
    max_q :
        Optional cap on PPCA factors per component.
    algorithm :
        ``auto`` (default), ``full``, or ``randomized`` SVD backend.
    normalize_means :
        If True, L2-normalise returned ``means`` for cosine consumers
        (raw EM means remain in each component fit's ``mu``).

    Returns
    -------
    MPPCAFit
        Frozen fit record. ``to_dict()`` yields the legacy key set
        (``responsibilities``, ``means``, ``pi``, ``sigma2``, ``n_iter``,
        ``component_fits``, …). Pass ``collect_ll_history=True`` to fill
        ``ll_history`` for L2 monotone-LL checks (omitted from ``to_dict``).
    """
    X = _as_embedding_matrix(X)
    if X.ndim != 2:
        raise ValueError(f"X must be 2-D, got shape {X.shape}")
    n, d = X.shape
    if k < 1:
        raise ValueError(f"k must be >= 1, got {k}")
    if n < k:
        raise ValueError(f"need at least k={k} points, got n={n}")
    if sigma2 <= 0:
        raise ValueError(f"sigma2 must be positive, got {sigma2}")

    weighted = row_weights is not None
    if row_weights is None:
        w = np.ones(n, dtype=float)
    else:
        w = np.asarray(row_weights, dtype=float).ravel()
        if w.shape[0] != n:
            raise ValueError(
                f"row_weights length {w.shape[0]} != n={n}"
            )
        w = np.clip(w, 0.0, None)
        if float(w.sum()) <= 0:
            raise ValueError("row_weights must sum to a positive mass")

    def _mixing(resp: np.ndarray) -> np.ndarray:
        return (resp * w[:, None]).sum(axis=0) / float(w.sum())

    # k=1: responsibilities are identically 1; k-means is a no-op in 3072-d.
    if k == 1:
        labels_init = np.zeros(n, dtype=int)
    else:
        km = KMeans(
            n_clusters=k,
            init="k-means++",
            random_state=seed,
            n_init=n_init,
        )
        if weighted:
            km.fit(X, sample_weight=w)
            labels_init = np.asarray(km.labels_, dtype=int)
        else:
            labels_init = np.asarray(km.fit_predict(X), dtype=int)
    R = np.zeros((n, k), dtype=float)
    R[np.arange(n), labels_init] = 1.0
    pi = _mixing(R)
    R_init = R.copy()

    def _m_step(resp: np.ndarray) -> list[dict]:
        return [
            fit_weighted_ppca(
                X,
                resp[:, j] * w,
                sigma2,
                max_q=max_q,
                algorithm=algorithm,
                seed=seed,
            )
            for j in range(k)
        ]

    component_fits: list[dict] = []
    n_iter = 0
    collapsed = False
    prev_ll: Optional[float] = None
    ll_history: list[float] = []
    if k == 1:
        # E-step cannot move; one M-step is the model.
        n_iter = 0
    else:
        for n_iter in range(1, max_iter + 1):
            component_fits = _m_step(R)
            log_lik = np.column_stack(
                [log_likelihood_ppca(X, fit, sigma2) for fit in component_fits]
            )
            # Empty components: zero prior mass → -inf joint
            log_pi = np.log(np.clip(pi, 1e-300, None))
            for j, fit in enumerate(component_fits):
                if fit.get("weight_sum", 0.0) <= 0:
                    log_pi[j] = -np.inf
            log_joint = log_lik + log_pi[None, :]
            R_new = _softmax_rows(log_joint)
            pi = _mixing(R_new)
            delta = float(np.max(np.abs(R_new - R)))
            ll = float(_logsumexp_rows(log_joint).sum())
            if collect_ll_history:
                ll_history.append(ll)
            R = R_new
            if delta < tol or _ll_converged(ll, prev_ll, n, ll_tol):
                break
            prev_ll = ll

    # Final M-step so returned fits match responsibilities
    component_fits = _m_step(R)
    means = np.vstack([fit["mu"] for fit in component_fits])
    if normalize_means:
        means = _l2_normalize_rows(means)

    # Guard: isotropic collapse (all q=0 + means coincide) leaves one MAP topic.
    # Fall back to k-means init hard responsibilities + member means.
    map_sizes = np.bincount(np.argmax(R, axis=1), minlength=k)
    if normalize_means and k >= 2:
        cos = means @ means.T
        np.fill_diagonal(cos, 0.0)
        max_mean_cos = float(cos.max()) if cos.size else 0.0
    else:
        max_mean_cos = 0.0
    if int((map_sizes > 0).sum()) <= 1 or max_mean_cos > 0.999:
        collapsed = True
        R = R_init
        pi = _mixing(R)
        component_fits = _m_step(R)
        means = np.vstack([fit["mu"] for fit in component_fits])
        if normalize_means:
            means = _l2_normalize_rows(means)

    payload: dict = {
        "responsibilities": R,
        "means": means,
        "pi": pi,
        "sigma2": float(sigma2),
        "n_iter": int(n_iter),
        "component_fits": component_fits,
        "seed": int(seed),
        "k": int(k),
        "collapsed": collapsed,
    }
    if collect_ll_history:
        payload["ll_history"] = tuple(ll_history)
    return MPPCAFit.from_dict(payload)


def fit_from_responsibilities(
    X: np.ndarray,
    R: np.ndarray,
    sigma2: float,
    *,
    seed: int = 0,
    max_iter: int = 30,
    tol: float = 1e-5,
    ll_tol: float = DEFAULT_LL_TOL,
    max_q: Optional[int] = None,
    algorithm: str = "auto",
    normalize_means: bool = True,
) -> MPPCAFit:
    """Run EM M-/E-steps starting from given responsibilities (fixed σ²)."""
    from .diagnostics import topic_fit_diagnostics

    X = _as_embedding_matrix(X)
    R = np.asarray(R, dtype=float)
    n, k = R.shape
    pi = R.mean(axis=0)
    n_iter = 0
    max_iter = max(0, int(max_iter))

    def _m_step(resp: np.ndarray) -> list[dict]:
        return [
            fit_weighted_ppca(
                X,
                resp[:, j],
                sigma2,
                max_q=max_q,
                algorithm=algorithm,
                seed=seed,
            )
            for j in range(k)
        ]

    if max_iter == 0:
        component_fits = _m_step(R)
        means = np.vstack([fit["mu"] for fit in component_fits])
        if normalize_means:
            means = _l2_normalize_rows(means)
        return MPPCAFit.from_dict(
            {
                "responsibilities": R,
                "means": means,
                "pi": pi,
                "sigma2": float(sigma2),
                "n_iter": 0,
                "component_fits": component_fits,
                "seed": int(seed),
                "k": int(k),
                "collapsed": bool(
                    topic_fit_diagnostics(
                        {
                            "responsibilities": R,
                            "means": means,
                            "sigma2": sigma2,
                            "k": k,
                            "component_fits": component_fits,
                        }
                    )["collapsed"]
                ),
            }
        )
    prev_ll: Optional[float] = None
    for n_iter in range(1, max_iter + 1):
        component_fits = _m_step(R)
        log_lik = np.column_stack(
            [log_likelihood_ppca(X, fit, sigma2) for fit in component_fits]
        )
        log_pi = np.log(np.clip(pi, 1e-300, None))
        for j, fit in enumerate(component_fits):
            if fit.get("weight_sum", 0.0) <= 0:
                log_pi[j] = -np.inf
        log_joint = log_lik + log_pi[None, :]
        R_new = _softmax_rows(log_joint)
        pi = R_new.mean(axis=0)
        delta = float(np.max(np.abs(R_new - R)))
        ll = float(_logsumexp_rows(log_joint).sum())
        R = R_new
        if delta < tol or _ll_converged(ll, prev_ll, n, ll_tol):
            break
        prev_ll = ll
    component_fits = _m_step(R)
    means = np.vstack([fit["mu"] for fit in component_fits])
    if normalize_means:
        means = _l2_normalize_rows(means)
    return MPPCAFit.from_dict(
        {
            "responsibilities": R,
            "means": means,
            "pi": pi,
            "sigma2": float(sigma2),
            "n_iter": int(n_iter),
            "component_fits": component_fits,
            "seed": int(seed),
            "k": int(k),
            "collapsed": bool(
                topic_fit_diagnostics(
                    {
                        "responsibilities": R,
                        "means": means,
                        "sigma2": sigma2,
                        "k": k,
                        "component_fits": component_fits,
                    }
                )["collapsed"]
            ),
        }
    )
