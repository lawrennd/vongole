"""Single-component weighted PPCA and SVD helpers (CIP-0005)."""

from __future__ import annotations

from typing import Any, Optional

import numpy as np

from .._sklearn_compat import randomized_svd
from ..transitions.helpers import as_embedding_matrix as _as_embedding_matrix

def log_likelihood_ppca(
    centroids: np.ndarray, lens_fit: dict, sigma2: float
) -> np.ndarray:
    """Log p(point | PPCA Gaussian), up to a shared constant.

    Uses Σ⁻¹ = U_q diag(1/λ_i) U_qᵀ + (1/σ²)(I − U_q U_qᵀ).
    """
    mu, U_q, lambdas_q, log_det = (
        lens_fit["mu"],
        lens_fit["U_q"],
        lens_fit["lambdas_q"],
        lens_fit["log_det"],
    )
    diff = centroids - mu
    if U_q.size > 0:
        v = diff @ U_q
        projected_sq = (v ** 2 / lambdas_q[None, :]).sum(axis=1)
        residual_sq = (diff ** 2).sum(axis=1) - (v ** 2).sum(axis=1)
    else:
        projected_sq = np.zeros(diff.shape[0])
        residual_sq = (diff ** 2).sum(axis=1)
    mahalanobis_sq = projected_sq + residual_sq / sigma2
    return -0.5 * mahalanobis_sq - 0.5 * log_det


# :func:`profile_topic_sigma2` (short profile grid, then fix).
DEFAULT_TOPIC_SIGMA2: float = 0.01
DEFAULT_EM_ACCEPT: int = 40


# Log-spaced candidate floors for one-shot topic σ² profiling.
# Softest non-collapsing value on this grid is selected.
DEFAULT_TOPIC_SIGMA2_GRID: tuple[float, ...] = (
    1e-4,
    3e-4,
    1e-3,
    3e-3,
    1e-2,
    3e-2,
    5e-2,
    1e-1,
    3e-1,
    1.0,
)

# Dense Gram + eigh is only for tiny cheap-side length. Above this, use
# randomized SVD (Halko, Martinsson, Tropp 2011 via sklearn).
DENSE_CHEAP_SIDE_MAX: int = 64
_RANDOMIZED_Q0: int = 32
DEFAULT_LL_TOL: float = 1e-6
# Cap on PPCA factors. Hitting this with λ_min > σ² is an explicit
# truncation, not a silent bug. Pass a larger ``max_q`` to raise it.
DEFAULT_MAX_Q: int = 128


def _l2_normalize_rows(X: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    X = np.asarray(X, dtype=float)
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    return X / np.clip(norms, eps, None)


def _logsumexp_rows(log_joint: np.ndarray) -> np.ndarray:
    """Row-wise logsumexp; ``-inf`` rows stay ``-inf``."""
    m = np.max(log_joint, axis=1, keepdims=True)
    finite = np.isfinite(m)
    m_safe = np.where(finite, m, 0.0)
    summed = np.exp(log_joint - m_safe).sum(axis=1)
    out = m.ravel() + np.log(summed + 1e-300)
    out = np.where(finite.ravel(), out, -np.inf)
    return out


def _ll_converged(
    ll: float, prev: Optional[float], n: int, ll_tol: float
) -> bool:
    if prev is None or ll_tol <= 0 or n <= 0:
        return False
    if not (np.isfinite(ll) and np.isfinite(prev)):
        return False
    return abs(ll - prev) / float(n) < ll_tol


def _resolve_svd_algorithm(algorithm: str, n: int, d: int, n_components: int) -> str:
    algo = str(algorithm).strip().lower()
    cheap = min(n, d)
    if algo == "auto":
        if n_components >= cheap or cheap <= DENSE_CHEAP_SIDE_MAX:
            return "full"
        return "randomized"
    if algo not in {"full", "randomized"}:
        raise ValueError(
            f"algorithm must be 'auto', 'full', or 'randomized', got {algorithm!r}"
        )
    if n_components >= cheap:
        return "full"
    return algo


def _full_leading_svd(
    Xw: np.ndarray, n_components: int
) -> tuple[np.ndarray, np.ndarray]:
    """Economy leading SVD via the cheap Gram (``min(n, d)`` side)."""
    n, d = Xw.shape
    k = int(min(max(n_components, 0), n, d))
    if k <= 0:
        return np.zeros(0, dtype=float), np.zeros((0, d), dtype=float)
    if n <= d:
        gram = Xw @ Xw.T
    else:
        gram = Xw.T @ Xw
    evals, evecs = np.linalg.eigh(gram)
    evals = evals[::-1]
    evecs = evecs[:, ::-1]
    evals = np.clip(evals[:k], 0.0, None)
    s = np.sqrt(evals)
    if n <= d:
        U = evecs[:, :k]
        Vt = np.zeros((k, d), dtype=float)
        good = s > 1e-12
        if np.any(good):
            Vt[good] = (Xw.T @ U[:, good] / s[good]).T
        return s, Vt
    return s, evecs[:, :k].T


def _leading_singular_vectors(
    Xw: np.ndarray,
    n_components: int,
    *,
    algorithm: str = "auto",
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(s, Vt)`` with at most ``n_components`` right singular vectors."""
    n, d = Xw.shape
    k = int(min(max(n_components, 0), n, d))
    if k <= 0:
        return np.zeros(0, dtype=float), np.zeros((0, d), dtype=float)
    algo = _resolve_svd_algorithm(algorithm, n, d, k)
    if algo == "full":
        return _full_leading_svd(Xw, k)
    n_over = min(10, max(1, min(n, d) - k))
    _, s, Vt = randomized_svd(
        Xw,
        n_components=k,
        n_oversamples=n_over,
        n_iter=3,
        random_state=int(seed),
    )
    return np.asarray(s, dtype=float), np.asarray(Vt, dtype=float)


def weighted_leading_ppca(
    Xw: np.ndarray,
    w_sum: float,
    sigma2: float,
    *,
    max_q: Optional[int] = None,
    q_min: int = 0,
    algorithm: str = "auto",
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Leading weighted PPCA factors of a centred matrix ``Xw = √w (x − μ)``.

    Returns ``(U_q, lambdas_q)`` with ``U_q`` of shape ``(d, q)``. ``q`` is
    ``max(#{λ > σ²}, q_min)`` capped by ``max_q`` / ``min(n-1, d-1)``.
    Randomized SVD grows ``q`` from 32 until the last returned λ is at or
    below the noise floor (or ``max_q`` is hit).
    """
    Xw = np.asarray(Xw, dtype=float)
    if Xw.ndim != 2:
        raise ValueError(f"Xw must be 2-D, got shape {Xw.shape}")
    n, d = Xw.shape
    q_cap = min(max(n - 1, 0), max(d - 1, 0))
    cap = int(max_q) if max_q is not None else DEFAULT_MAX_Q
    q_cap = min(q_cap, max(cap, 0))
    q_min_i = max(0, min(int(q_min), q_cap))
    if q_cap <= 0:
        return np.zeros((d, 0), dtype=float), np.zeros(0, dtype=float)

    algo = _resolve_svd_algorithm(algorithm, n, d, q_cap)
    if algo == "randomized":
        q_req = max(q_min_i, min(_RANDOMIZED_Q0, q_cap))
        s = np.zeros(0, dtype=float)
        Vt = np.zeros((0, d), dtype=float)
        while True:
            s, Vt = _leading_singular_vectors(
                Xw, q_req, algorithm="randomized", seed=seed
            )
            lambdas = (s ** 2) / w_sum if w_sum > 0 else (s ** 2)
            if (
                q_req >= q_cap
                or lambdas.size == 0
                or float(lambdas[-1]) <= sigma2
            ):
                break
            q_req = min(q_cap, max(q_req * 2, q_req + 1))
    else:
        s, Vt = _leading_singular_vectors(
            Xw, q_cap, algorithm="full", seed=seed
        )
        lambdas = (s ** 2) / w_sum if w_sum > 0 else (s ** 2)

    q = int(np.sum(lambdas > sigma2)) if lambdas.size else 0
    q = max(q, q_min_i)
    q = min(q, int(lambdas.shape[0]))
    if q <= 0:
        return np.zeros((d, 0), dtype=float), np.zeros(0, dtype=float)
    return Vt[:q].T, lambdas[:q]


def fit_weighted_ppca(
    X: np.ndarray,
    weights: np.ndarray,
    sigma2: float,
    *,
    max_q: Optional[int] = None,
    q_min: int = 0,
    algorithm: str = "auto",
    seed: int = 0,
) -> dict:
    """PPCA Gaussian for one component under soft (or hard) weights.

    Mean is the responsibility-weighted mean. Covariance uses a weighted
    leading SVD of centred points (``sqrt(w_i) (x_i - μ)``); eigenvalues
    are ``s² / Σ w``. Factors with eigenvalue > ``sigma2`` are retained.
    The hot path requests only that leading subspace (randomized SVD, or
    cheap-side Gram + eigh when ``min(n, d)`` is tiny).
    """
    X = _as_embedding_matrix(X)
    w = np.asarray(weights, dtype=float).ravel()
    if X.ndim != 2:
        raise ValueError(f"X must be 2-D, got shape {X.shape}")
    if w.shape[0] != X.shape[0]:
        raise ValueError("weights length must match X rows")
    if sigma2 <= 0:
        raise ValueError(f"sigma2 must be positive, got {sigma2}")

    w_sum = float(w.sum())
    d = X.shape[1]
    if w_sum <= 0:
        mu = np.zeros(d)
        return {
            "mu": mu,
            "U_q": np.zeros((d, 0)),
            "lambdas_q": np.zeros(0),
            "log_det": d * np.log(sigma2),
            "q": 0,
            "weight_sum": 0.0,
        }

    mu = (w[:, None] * X).sum(axis=0) / w_sum
    Xc = X - mu
    # Effective sample size for truncation / empty-component guard
    n_eff = float((w > 0).sum())
    if n_eff < 2:
        return {
            "mu": mu,
            "U_q": np.zeros((d, 0)),
            "lambdas_q": np.zeros(0),
            "log_det": d * np.log(sigma2),
            "q": 0,
            "weight_sum": w_sum,
        }

    sw = np.sqrt(np.clip(w, 0.0, None))
    Xw = sw[:, None] * Xc
    # High-d embeddings + tiny / imbalanced responsibilities can make the
    # weighted matrix ill-conditioned; never let SVD kill the whole EM fit.
    Xw = np.nan_to_num(Xw, nan=0.0, posinf=0.0, neginf=0.0)
    try:
        U_q, lambdas_q = weighted_leading_ppca(
            Xw,
            w_sum,
            sigma2,
            max_q=max_q,
            q_min=q_min,
            algorithm=algorithm,
            seed=seed,
        )
    except np.linalg.LinAlgError:
        scale = float(np.linalg.norm(Xw)) + 1e-12
        jitter = (1e-8 * scale) * np.random.default_rng(int(seed)).standard_normal(
            Xw.shape
        )
        try:
            U_q, lambdas_q = weighted_leading_ppca(
                Xw + jitter,
                w_sum,
                sigma2,
                max_q=max_q,
                q_min=q_min,
                algorithm=algorithm,
                seed=seed,
            )
        except np.linalg.LinAlgError:
            return {
                "mu": mu,
                "U_q": np.zeros((d, 0)),
                "lambdas_q": np.zeros(0),
                "log_det": d * np.log(sigma2),
                "q": 0,
                "weight_sum": w_sum,
            }
    q = int(U_q.shape[1]) if U_q.ndim == 2 else 0
    log_det = float(np.sum(np.log(lambdas_q))) + (d - q) * float(np.log(sigma2))
    return {
        "mu": mu,
        "U_q": U_q,
        "lambdas_q": lambdas_q,
        "log_det": log_det,
        "q": q,
        "weight_sum": w_sum,
    }

