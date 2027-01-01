"""Optional scikit-learn with numpy fallbacks for grain/VQ CI."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from sklearn.cluster import AgglomerativeClustering as _Agglomerative

try:
    from sklearn.cluster import AgglomerativeClustering as AgglomerativeClustering
    from sklearn.cluster import KMeans as SklearnKMeans
    from sklearn.utils.extmath import randomized_svd as sklearn_randomized_svd

    HAS_SKLEARN = True
except Exception:  # pragma: no cover - missing or ABI-broken sklearn
    AgglomerativeClustering = None  # type: ignore[misc, assignment]
    SklearnKMeans = None  # type: ignore[misc, assignment]
    sklearn_randomized_svd = None
    HAS_SKLEARN = False


def randomized_svd(
    M: np.ndarray,
    n_components: int,
    *,
    n_iter: int = 5,
    n_oversamples: int = 10,
    random_state: int | None = 0,
    **_kwargs: Any,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """SVD truncate; sklearn randomized path when available."""
    if HAS_SKLEARN and sklearn_randomized_svd is not None:
        return sklearn_randomized_svd(
            M,
            n_components=n_components,
            n_iter=n_iter,
            n_oversamples=n_oversamples,
            random_state=random_state,
        )
    U, s, Vt = np.linalg.svd(np.asarray(M, dtype=float), full_matrices=False)
    k = min(int(n_components), s.shape[0])
    return U[:, :k], s[:k], Vt[:k]


def _lloyd_kmeans(
    X: np.ndarray,
    n_clusters: int,
    *,
    max_iter: int = 300,
    seed: int = 0,
    sample_weight: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Simple Lloyd k-means (numpy) for installs without scikit-learn."""
    rng = np.random.default_rng(int(seed))
    n = X.shape[0]
    k = int(n_clusters)
    weights = (
        np.ones(n, dtype=float)
        if sample_weight is None
        else np.asarray(sample_weight, dtype=float).ravel()
    )
    if weights.shape[0] != n:
        raise ValueError(f"sample_weight length {weights.shape[0]} != n={n}")
    # k-means++-ish: first centre random, rest by distance probability
    centres = np.empty((k, X.shape[1]), dtype=float)
    centres[0] = X[int(rng.integers(0, n))]
    for j in range(1, k):
        d2 = ((X[:, None, :] - centres[None, :j, :]) ** 2).sum(axis=2).min(axis=1)
        d2 = np.maximum(d2, 0.0) * weights
        total = float(d2.sum())
        if total <= 0:
            centres[j] = X[int(rng.integers(0, n))]
        else:
            centres[j] = X[int(rng.choice(n, p=d2 / total))]
    labels = np.zeros(n, dtype=int)
    for _ in range(int(max_iter)):
        d2 = ((X[:, None, :] - centres[None, :, :]) ** 2).sum(axis=2)
        new_labels = np.argmin(d2, axis=1).astype(int)
        if np.array_equal(new_labels, labels):
            labels = new_labels
            break
        labels = new_labels
        for j in range(k):
            mask = labels == j
            if not np.any(mask):
                centres[j] = X[int(rng.integers(0, n))]
                continue
            w = weights[mask]
            centres[j] = (X[mask] * w[:, None]).sum(axis=0) / max(float(w.sum()), 1e-12)
    inertia = float(
        (
            weights
            * ((X - centres[labels]) ** 2).sum(axis=1)
        ).sum()
    )
    return labels, centres, inertia


class KMeans:
    """Thin wrapper matching the sklearn ``KMeans`` surface grain uses."""

    def __init__(
        self,
        n_clusters: int = 8,
        *,
        init: str = "k-means++",
        n_init: int = 10,
        max_iter: int = 300,
        random_state: int = 0,
    ) -> None:
        self.n_clusters = int(n_clusters)
        self.init = init
        self.n_init = int(n_init)
        self.max_iter = int(max_iter)
        self.random_state = int(random_state)
        self.labels_: np.ndarray | None = None
        self.cluster_centers_: np.ndarray | None = None
        self.inertia_: float = 0.0
        self._est = None
        if HAS_SKLEARN and SklearnKMeans is not None:
            self._est = SklearnKMeans(
                n_clusters=self.n_clusters,
                init=str(self.init),
                n_init=self.n_init,
                max_iter=self.max_iter,
                random_state=self.random_state,
            )

    def fit(self, X: np.ndarray, sample_weight: Any = None) -> KMeans:
        if self._est is not None:
            self._est.fit(X, sample_weight=sample_weight)
            self.labels_ = np.asarray(self._est.labels_, dtype=int)
            self.cluster_centers_ = np.asarray(
                self._est.cluster_centers_, dtype=float
            )
            # ty: scikit-learn infers None here, but ``fit`` has just set it.
            self.inertia_ = float(self._est.inertia_)  # ty: ignore[invalid-argument-type]
            return self
        labels, centres, inertia = _lloyd_kmeans(
            np.asarray(X, dtype=float),
            self.n_clusters,
            max_iter=self.max_iter,
            seed=self.random_state,
            sample_weight=(
                None
                if sample_weight is None
                else np.asarray(sample_weight, dtype=float)
            ),
        )
        self.labels_ = labels
        self.cluster_centers_ = centres
        self.inertia_ = inertia
        return self

    def fit_predict(self, X: np.ndarray, sample_weight: Any = None) -> np.ndarray:
        self.fit(X, sample_weight=sample_weight)
        assert self.labels_ is not None
        return self.labels_


def require_agglomerative() -> type[_Agglomerative]:
    """Return sklearn AgglomerativeClustering or raise an actionable error."""
    if not HAS_SKLEARN or AgglomerativeClustering is None:
        raise ImportError(
            "agglomerative grain clustering requires vongole[grain] "
            "(scikit-learn); use cluster_method=kmeans or mppca without it"
        )
    return AgglomerativeClustering
