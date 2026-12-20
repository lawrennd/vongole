"""Vector quantisation of phrase embeddings (CIP-001A / CIP-0005 Phase 3–4).

K-means codebook on the packed phrase row. Cluster = fine cell; 04_grain
reads the centroids as its grain. Phrase-to-lens membership is QR.
"""

from __future__ import annotations

import json
from typing import Any, Mapping

import numpy as np

from .transitions.helpers import as_embedding_matrix, l2_normalize_rows, phrase_list
from .kmeans import fit_kmeans

__all__ = [
    "VQ_FIT_FIELDS",
    "VQ_WALK_FIELDS",
    "expand_vq_responsibilities",
    "subject_vq_fit",
    "vq_walk_figure",
]

VQ_WALK_FIELDS: tuple[str, ...] = ("vq_spec",)

VQ_FIT_FIELDS: tuple[str, ...] = (
    "cluster_ids",
    "codebook_embeddings",
    "codebook_phrases",
    "vq_mass",
    "vq_spec",
    "n_vq",
    "vq_inertia",
    "vq_n_phrases",
)


def _spec_for_store(spec: Any) -> str:
    """Parquet cannot mix list traces with a layout mapping; store JSON."""
    if spec is None or spec == "":
        return ""
    if isinstance(spec, str):
        return spec
    return json.dumps(spec)


def expand_vq_responsibilities(cluster_ids, codebook_responsibilities) -> np.ndarray:
    """Lift codebook ``R`` (m × L) to phrase rows via one-hot ``Q``: ``QR``."""
    ids = np.asarray(cluster_ids, dtype=int).ravel()
    R = np.asarray(codebook_responsibilities, dtype=float)
    if R.ndim != 2:
        raise ValueError(
            f"codebook responsibilities must be 2-D, got shape {R.shape}"
        )
    if ids.size == 0:
        raise ValueError("cluster_ids must be non-empty")
    if int(ids.min()) < 0 or int(ids.max()) >= R.shape[0]:
        raise ValueError(
            f"cluster_ids range [{int(ids.min())}, {int(ids.max())}] is "
            f"outside codebook rows {R.shape[0]}"
        )
    return R[ids]


def subject_vq_fit(
    embeddings,
    phrases=None,
    n_vq: int = 64,
    force_refit: bool = False,  # accepted; ignored (CIP-001F memo replaces it)
    cluster_ids=None,
    vq_spec=None,
    codebook_embeddings=None,
    codebook_phrases=None,
    vq_mass=None,
    vq_inertia=None,
    seed: int = 0,
    kmeans_init: str = "k-means++",
    kmeans_n_init: int = 10,
    kmeans_max_iter: int = 300,
    vq_walk_speed: float = 0.08,
    vq_walk_frames: int = 48,
    vq_walk_subspace: int = 8,
    vq_walk_linger: bool = True,
    **_kwargs,
) -> Mapping[str, Any]:
    """Fit a k-means codebook and a Brownian projection-walk figure.

    Returns a name→value mapping matching ``03_vq`` fields::

        cluster_ids, codebook_embeddings, codebook_phrases, vq_mass,
        vq_spec, n_vq, vq_inertia, vq_n_phrases.

    Centroids are not written over input ``embeddings`` (phrase vectors).
    """
    del force_refit, cluster_ids, vq_spec, codebook_embeddings
    del codebook_phrases, vq_mass, vq_inertia
    X = as_embedding_matrix(embeddings)
    if X.ndim != 2 or X.shape[0] == 0:
        raise ValueError(
            f"VQ embeddings must be non-empty 2-D, got shape {X.shape}"
        )
    n = int(X.shape[0])
    m = min(64 if n_vq is None else int(n_vq), n)
    if m < 1:
        raise ValueError(f"n_vq must be >= 1, got {n_vq!r}")

    packed = fit_kmeans(
        X,
        m,
        init=kmeans_init if kmeans_init not in (None, "") else "k-means++",
        n_init=10 if kmeans_n_init is None else int(kmeans_n_init),
        max_iter=300 if kmeans_max_iter is None else int(kmeans_max_iter),
        seed=0 if seed is None else int(seed),
    )
    labels = np.asarray(packed["labels"], dtype=int)
    centres = np.asarray(packed.get("centers"), dtype=float)
    if centres.ndim != 2 or centres.shape[0] != m:
        centres = np.vstack(
            [
                X[labels == j].mean(axis=0) if np.any(labels == j) else np.zeros(X.shape[1])
                for j in range(m)
            ]
        )
    mass = np.bincount(np.clip(labels, 0, m - 1), minlength=m).astype(float)
    phrase_vals = phrase_list(phrases, n)
    exemplars: list[str] = []
    Xl = l2_normalize_rows(X)
    Cl = l2_normalize_rows(centres)
    for j in range(m):
        idx = np.where(labels == j)[0]
        if idx.size == 0:
            exemplars.append("—")
            continue
        sim = Xl[idx] @ Cl[j]
        exemplars.append(phrase_vals[int(idx[int(np.argmax(sim))])])

    from .figures import vq_projection_walk_plotly_spec

    linger = True if vq_walk_linger is None else bool(vq_walk_linger)
    spec = vq_projection_walk_plotly_spec(
        X,
        labels,
        centres,
        phrases=phrase_vals,
        masses=mass,
        n_frames=48 if vq_walk_frames is None else int(vq_walk_frames),
        speed=0.08 if vq_walk_speed is None else float(vq_walk_speed),
        subspace=8 if vq_walk_subspace is None else int(vq_walk_subspace),
        linger=linger,
        seed=0 if seed is None else int(seed),
    ) or {}

    return {
        "cluster_ids": labels.tolist(),
        "codebook_embeddings": l2_normalize_rows(centres).tolist(),
        "codebook_phrases": exemplars,
        "vq_mass": mass.tolist(),
        "vq_spec": _spec_for_store(spec),
        "n_vq": int(m),
        "vq_inertia": float(packed.get("inertia", 0.0)),
        "vq_n_phrases": n,
    }


def _is_empty_walk_input(value: Any) -> bool:
    if value is None or value == "":
        return True
    if isinstance(value, (float, np.floating)):
        return bool(np.isnan(value))
    if type(value).__name__ == "NAType":
        return True
    return False


def vq_walk_figure(
    embeddings,
    cluster_ids,
    phrases=None,
    vq_mass=None,
    seed: int = 0,
    vq_walk_speed: float = 0.08,
    vq_walk_frames: int = 48,
    vq_walk_subspace: int = 8,
    vq_walk_linger: bool = True,
    **_kwargs,
) -> Mapping[str, Any]:
    """Build the Brownian 2-D projection-walk Plotly spec from VQ geometry.

    Centres are recomputed as member means of ``embeddings`` grouped by
    ``cluster_ids`` (never from L2-normalised ``codebook_embeddings``).
    Returns ``{"vq_spec": ""}`` when ``embeddings`` or ``cluster_ids`` are
    missing, empty, or incompatible so an unfitted page renders cleanly.
    """
    if _is_empty_walk_input(embeddings) or _is_empty_walk_input(cluster_ids):
        return {"vq_spec": ""}
    try:
        X = as_embedding_matrix(embeddings)
    except (TypeError, ValueError):
        return {"vq_spec": ""}
    if X.ndim != 2 or X.shape[0] < 3 or X.shape[1] < 2:
        return {"vq_spec": ""}
    n = int(X.shape[0])

    try:
        ids_float = np.asarray(cluster_ids, dtype=float).ravel()
    except (TypeError, ValueError):
        return {"vq_spec": ""}
    if (
        ids_float.size == 0
        or ids_float.shape[0] != n
        or not np.isfinite(ids_float).all()
    ):
        return {"vq_spec": ""}
    labels = ids_float.astype(int)
    if int(labels.min()) < 0:
        return {"vq_spec": ""}

    present_ids = np.unique(labels)
    centres = np.vstack(
        [X[labels == int(c)].mean(axis=0) for c in present_ids]
    )
    labels_compact = np.searchsorted(present_ids, labels)

    masses_use: np.ndarray | None = None
    if not _is_empty_walk_input(vq_mass):
        try:
            mass_raw = np.asarray(vq_mass, dtype=float).ravel()
        except (TypeError, ValueError):
            mass_raw = np.zeros(0, dtype=float)
        if (
            mass_raw.size > int(present_ids.max())
            and np.isfinite(mass_raw[present_ids]).all()
        ):
            masses_use = mass_raw[present_ids]
    if masses_use is None:
        masses_use = np.bincount(
            labels_compact, minlength=int(present_ids.size)
        ).astype(float)

    phrase_vals = phrase_list(
        None if _is_empty_walk_input(phrases) else phrases, n
    )
    from .figures import vq_projection_walk_plotly_spec

    spec = vq_projection_walk_plotly_spec(
        X,
        labels_compact,
        centres,
        phrases=phrase_vals,
        masses=masses_use,
        n_frames=48 if vq_walk_frames is None else int(vq_walk_frames),
        speed=0.08 if vq_walk_speed is None else float(vq_walk_speed),
        subspace=8 if vq_walk_subspace is None else int(vq_walk_subspace),
        linger=True if vq_walk_linger is None else bool(vq_walk_linger),
        seed=0 if seed is None else int(seed),
    )
    return {"vq_spec": _spec_for_store(spec) if spec else ""}
