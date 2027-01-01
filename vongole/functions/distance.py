"""Document-level EMD, MDS, and permutation tests (CIP-0002 Wave 2).

Ported from referia ``assess.compute.distance`` as free functions. EMD needs
``vongole[distance]`` (POT); without it the façade raises ``ImportError``.
Plotly figure specs are plain dicts (no plotly import).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

__all__ = [
    "as_embedding_matrix",
    "axis_correlates",
    "chapter_display_name",
    "classical_mds",
    "cluster_ids_missing",
    "cosine_ground_cost",
    "distance_tests_markdown",
    "document_soft_topic_distributions",
    "emd_distance_matrix",
    "expand_vq_responsibilities",
    "permanova",
    "permdisp",
    "run_document_distance_analysis",
    "topic_means_from_responsibilities",
]

_CHAPTER_RE = re.compile(r"chapter[_-]?(\d+)$", re.IGNORECASE)
_GROUP_PALETTE = [
    "#1f77b4",
    "#ff7f0e",
    "#2ca02c",
    "#d62728",
    "#9467bd",
    "#8c564b",
]


def _as_float_knob(value: Any, default: float) -> float:
    if value is None or value == "":
        return float(default)
    try:
        f = float(value)
    except (TypeError, ValueError):
        return float(default)
    if not np.isfinite(f):
        return float(default)
    return f


def cluster_ids_missing(value: Any) -> bool:
    """True when VQ ``cluster_ids`` were not joined onto the analysis row."""
    if value is None:
        return True
    if isinstance(value, str):
        if not value.strip():
            return True
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return True
    try:
        if isinstance(value, (float, np.floating)) and not np.isfinite(value):
            return True
    except TypeError:
        pass
    try:
        arr = np.asarray(value)
        if arr.dtype == object and arr.size == 1:
            inner = arr.reshape(-1)[0]
            if inner is None:
                return True
            arr = np.asarray(inner)
        return arr.size == 0
    except (TypeError, ValueError):
        return True


def chapter_display_name(doc_id: Any, titles: Mapping | None = None) -> str:
    """Human chapter label for heatmap/radar axes."""
    raw = str(doc_id)
    names = {str(k): str(v) for k, v in dict(titles or {}).items()}
    if raw in names:
        return names[raw]
    stem = Path(raw).name
    if stem in names:
        return names[stem]
    key = Path(stem).stem
    if key in names:
        return names[key]
    if key.lower() == "foreword":
        return "Foreword"
    match = _CHAPTER_RE.match(key)
    if match:
        return f"Chapter {int(match.group(1))}"
    return key.replace("_", " ")


def as_embedding_matrix(X: Any) -> np.ndarray:
    """C-contiguous ``(n, d)`` float64, including object columns of lists."""
    arr = np.asarray(X)
    if arr.ndim == 2 and arr.dtype != object:
        return np.ascontiguousarray(arr, dtype=np.float64)
    if arr.dtype != object and arr.ndim != 2:
        raise ValueError(f"embeddings must be 2-D, got shape {arr.shape}")
    seq = arr.tolist() if isinstance(arr, np.ndarray) else list(X)
    if not seq:
        return np.zeros((0, 0), dtype=np.float64)
    rows = [np.asarray(row, dtype=np.float64).reshape(-1) for row in seq]
    d = int(rows[0].shape[0])
    out = np.empty((len(rows), d), dtype=np.float64, order="C")
    for i, row in enumerate(rows):
        if int(row.shape[0]) != d:
            raise ValueError(
                f"embedding row {i} has length {row.shape[0]}, expected {d}"
            )
        out[i] = row
    return out


def expand_vq_responsibilities(
    cluster_ids: ArrayLike, codebook_responsibilities: ArrayLike
) -> np.ndarray:
    """Lift codebook ``R`` (m × L) to phrase rows via cluster index: ``R[ids]``."""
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


def _require_ot() -> ModuleType:
    try:
        import ot
    except ImportError as exc:
        raise ImportError(
            "POT is required for EMD. Install: pip install 'vongole[distance]'"
        ) from exc
    return ot


def _as_2d(name: str, value: ArrayLike) -> np.ndarray:
    arr = np.asarray(value, dtype=float)
    if arr.ndim != 2:
        raise ValueError(f"{name} must be 2-D, got shape {arr.shape}")
    return np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)


def _l2_rows(X: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    return X / np.clip(norms, eps, None)


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    return value


def document_soft_topic_distributions(
    doc_ids: Sequence,
    responsibilities: ArrayLike,
    *,
    min_mass: float = 50.0,
) -> tuple[np.ndarray, list[str], list[float]]:
    """Soft topic histograms: normalised sum of phrase responsibilities per document."""
    R = _as_2d("responsibilities", responsibilities)
    ids = [str(d) for d in list(doc_ids)]
    if len(ids) != R.shape[0]:
        raise ValueError(
            f"doc_ids length {len(ids)} != responsibilities rows {R.shape[0]}"
        )
    k = R.shape[1]
    order: list[str] = []
    seen: dict[str, int] = {}
    sums: dict[str, np.ndarray] = {}
    for doc, row in zip(ids, R):
        if doc not in seen:
            seen[doc] = len(order)
            order.append(doc)
            sums[doc] = np.zeros(k, dtype=float)
        sums[doc] += row
    kept_ids: list[str] = []
    mass: list[float] = []
    rows: list[np.ndarray] = []
    threshold = float(min_mass) if min_mass is not None else 0.0
    for doc in sorted(order):
        total = float(sums[doc].sum())
        if total < threshold:
            continue
        kept_ids.append(doc)
        mass.append(total)
        rows.append(sums[doc] / total if total > 0 else sums[doc])
    if not rows:
        return np.zeros((0, k), dtype=float), [], []
    return np.vstack(rows), kept_ids, mass


def topic_means_from_responsibilities(
    embeddings: ArrayLike, responsibilities: ArrayLike
) -> np.ndarray:
    """Responsibility-weighted topic means, L2-normalised (k × d)."""
    X = _as_2d("embeddings", embeddings)
    R = _as_2d("responsibilities", responsibilities)
    if X.shape[0] != R.shape[0]:
        raise ValueError(
            f"embeddings rows {X.shape[0]} != responsibilities rows {R.shape[0]}"
        )
    mass = R.sum(axis=0)
    means = (R.T @ X) / np.clip(mass[:, None], 1e-12, None)
    return _l2_rows(means)


def cosine_ground_cost(topic_means: ArrayLike) -> np.ndarray:
    """Cosine distance between topic means (k × k, zero diagonal, ≥ 0)."""
    C = _l2_rows(_as_2d("topic_means", topic_means))
    M = 1.0 - C @ C.T
    np.fill_diagonal(M, 0.0)
    return np.clip(M, 0.0, None)


def emd_distance_matrix(P: ArrayLike, ground_cost: ArrayLike) -> np.ndarray:
    """Pairwise Earth Mover's Distance between rows of *P* under *ground_cost*."""
    ot = _require_ot()
    P = np.ascontiguousarray(_as_2d("P", P), dtype=np.float64)
    M = np.ascontiguousarray(_as_2d("ground_cost", ground_cost), dtype=np.float64)
    n = P.shape[0]
    D = np.zeros((n, n), dtype=float)
    for i in range(n):
        a = np.ascontiguousarray(P[i], dtype=np.float64)
        for j in range(i + 1, n):
            b = np.ascontiguousarray(P[j], dtype=np.float64)
            D[i, j] = D[j, i] = float(ot.emd2(a, b, M))
    return D


def classical_mds(emd_matrix: ArrayLike, n_components: int = 2) -> dict[str, Any]:
    """Classical (Torgerson) MDS / principal coordinates analysis."""
    D = _as_2d("emd_matrix", emd_matrix)
    n = D.shape[0]
    if n == 0:
        return {
            "coords": np.zeros((0, int(n_components))),
            "eigenvalues": np.array([]),
            "explained": np.zeros((int(n_components),)),
            "negative_ratio": 0.0,
        }
    J = np.eye(n) - np.ones((n, n)) / n
    B = -0.5 * J @ (D**2) @ J
    w, V = np.linalg.eigh(B)
    order = np.argsort(w)[::-1]
    w, V = w[order], V[:, order]
    pos = w > 1e-12
    pos_sum = float(w[pos].sum()) if np.any(pos) else 1.0
    full = V[:, pos] * np.sqrt(w[pos]) if np.any(pos) else np.zeros((n, 0))
    k = int(n_components)
    coords = np.zeros((n, k))
    take = min(k, full.shape[1])
    if take:
        coords[:, :take] = full[:, :take]
    explained = np.zeros(k)
    if take:
        explained[:take] = w[:take] / pos_sum
    return {
        "coords": coords,
        "eigenvalues": w,
        "explained": explained,
        "negative_ratio": float(-w[w < -1e-12].sum() / pos_sum),
        "full_coords": full,
    }


def _pseudo_f(D2: np.ndarray, groups: np.ndarray) -> tuple[float, float]:
    n = len(groups)
    labels = np.unique(groups)
    a = len(labels)
    if a < 2 or n <= a:
        return float("nan"), 0.0
    iu = np.triu_indices(n, 1)
    ss_total = D2[iu].sum() / n
    ss_within = 0.0
    for g in labels:
        idx = np.where(groups == g)[0]
        if len(idx) > 1:
            sub = D2[np.ix_(idx, idx)]
            ss_within += sub[np.triu_indices(len(idx), 1)].sum() / len(idx)
    ss_between = ss_total - ss_within
    denom = ss_within / (n - a)
    if denom <= 0:
        return float("nan"), 0.0
    f = (ss_between / (a - 1)) / denom
    return float(f), float(ss_between / ss_total) if ss_total else 0.0


def permanova(
    emd_matrix: ArrayLike, groups: Sequence, n_perm: int = 999, seed: int = 0
) -> dict[str, float]:
    """One-way PERMANOVA on a distance matrix."""
    group_ids = np.asarray(list(groups))
    D2 = _as_2d("emd_matrix", emd_matrix) ** 2
    f_obs, r2 = _pseudo_f(D2, group_ids)
    n_perm = int(n_perm)
    rng = np.random.default_rng(int(seed))
    if not np.isfinite(f_obs) or n_perm < 1:
        p_value = 1.0
    else:
        exceed = sum(
            _pseudo_f(D2, rng.permutation(group_ids))[0] >= f_obs
            for _ in range(n_perm)
        )
        p_value = (1 + exceed) / (1 + n_perm)
    return {
        "pseudo_F": f_obs,
        "R2": r2,
        "p_value": float(p_value),
        "n_docs": int(len(group_ids)),
        "n_groups": int(len(np.unique(group_ids))),
        "n_perm": n_perm,
    }


def permdisp(
    emd_matrix: ArrayLike, groups: Sequence, n_perm: int = 999, seed: int = 0
) -> dict[str, Any]:
    """Test whether groups differ in multivariate dispersion."""
    group_ids = np.asarray(list(groups))
    X = classical_mds(emd_matrix)["full_coords"]
    if X.size == 0:
        X = np.zeros((len(group_ids), 1))
    labels = np.unique(group_ids)
    z = np.zeros(len(group_ids))
    for g in labels:
        idx = group_ids == g
        centroid = X[idx].mean(axis=0) if idx.any() else 0.0
        z[idx] = np.linalg.norm(X[idx] - centroid, axis=1)

    def _anova_f(values: np.ndarray, grp: np.ndarray) -> float:
        if len(labels) < 2 or len(values) <= len(labels):
            return float("nan")
        grand = values.mean()
        ssb = sum(
            (grp == g).sum() * (values[grp == g].mean() - grand) ** 2
            for g in labels
        )
        ssw = sum(
            ((values[grp == g] - values[grp == g].mean()) ** 2).sum()
            for g in labels
        )
        denom = ssw / (len(values) - len(labels))
        if denom <= 0:
            return float("nan")
        return (ssb / (len(labels) - 1)) / denom

    f_obs = _anova_f(z, group_ids)
    n_perm = int(n_perm)
    rng = np.random.default_rng(int(seed))
    if not np.isfinite(f_obs) or n_perm < 1:
        p_value = 1.0
    else:
        exceed = sum(
            _anova_f(z, rng.permutation(group_ids)) >= f_obs for _ in range(n_perm)
        )
        p_value = (1 + exceed) / (1 + n_perm)
    return {
        "F": f_obs,
        "p_value": float(p_value),
        "n_perm": n_perm,
        "mean_distance_to_centroid": {
            str(g): float(z[group_ids == g].mean()) for g in labels
        },
    }


def axis_correlates(
    mds_coords: ArrayLike,
    P: ArrayLike,
    topic_labels: Mapping | None = None,
    top: int = 5,
) -> list[dict[str, Any]]:
    """Topics whose document shares correlate most with each MDS axis."""
    coords = np.asarray(mds_coords, dtype=float)
    P = _as_2d("P", P)
    if coords.ndim != 2 or coords.shape[0] != P.shape[0]:
        raise ValueError("mds_coords and P must share a document axis")
    labels = topic_labels or {}
    rows: list[dict[str, Any]] = []
    for a in range(coords.shape[1]):
        r = np.array(
            [
                float(np.corrcoef(coords[:, a], P[:, k])[0, 1])
                if P[:, k].std() > 0 and coords[:, a].std() > 0
                else 0.0
                for k in range(P.shape[1])
            ]
        )
        r = np.nan_to_num(r, nan=0.0)
        order = np.argsort(r)
        for end, idxs in (("negative", order[:top]), ("positive", order[::-1][:top])):
            for k in idxs:
                key = f"T{k}"
                label = labels.get(key, labels.get(k, labels.get(str(k), key)))
                rows.append(
                    {
                        "axis": a + 1,
                        "end": end,
                        "topic_id": int(k),
                        "label": str(label),
                        "r": float(r[k]),
                    }
                )
    return rows


def distance_tests_markdown(
    permanova_res: Mapping | None,
    permdisp_res: Mapping | None,
    correlates: Sequence[Mapping] | None = None,
    *,
    note: str = "",
) -> str:
    """Markdown summary for a distance-analysis review pane."""
    lines: list[str] = []
    if note:
        lines.append(str(note).rstrip() + "\n")
    if permanova_res:
        lines.append("### PERMANOVA")
        lines.append(
            f"pseudo-F = {permanova_res.get('pseudo_F', '—')}, "
            f"R² = {permanova_res.get('R2', '—')}, "
            f"p = {permanova_res.get('p_value', '—')} "
            f"(n_perm={permanova_res.get('n_perm', '—')}, "
            f"n_docs={permanova_res.get('n_docs', '—')}, "
            f"n_groups={permanova_res.get('n_groups', '—')})."
        )
        lines.append("")
    if permdisp_res:
        lines.append("### PERMDISP")
        lines.append(
            f"F = {permdisp_res.get('F', '—')}, "
            f"p = {permdisp_res.get('p_value', '—')}."
        )
        spread = permdisp_res.get("mean_distance_to_centroid") or {}
        for group, dist in spread.items():
            lines.append(f"- {group}: mean distance to centroid {dist}")
        lines.append("")
    if correlates:
        lines.append("### Axis correlates")
        for row in correlates:
            lines.append(
                f"- MDS{row.get('axis')} {row.get('end')}: "
                f"{row.get('label')} (r={row.get('r')})"
            )
        lines.append("")
    return "\n".join(lines).strip() + ("\n" if lines else "")


def _topic_names(labels: Mapping | None, n: int) -> list[str]:
    if not labels:
        return [f"T{i}" for i in range(n)]
    out = []
    for i in range(n):
        key = f"T{i}"
        out.append(str(labels.get(key, labels.get(i, labels.get(str(i), key)))))
    return out


def _groups_for_docs(
    docs_kept: Sequence[str],
    *,
    groups: Iterable[object] | None = None,
    doc_ids: Sequence[object] | None = None,
    doc_group: Mapping | None = None,
    group_field: str | None = None,
    display_names: Sequence[str] | None = None,
) -> list[str] | None:
    field = str(group_field or "").strip().lower()
    if field in {"chapter", "doc", "document", "doc_id", "filename"}:
        if display_names is not None and len(list(display_names)) == len(docs_kept):
            return [str(n) for n in display_names]
        return [chapter_display_name(d) for d in docs_kept]
    if doc_group:
        return [str(doc_group.get(d, doc_group.get(str(d), ""))) for d in docs_kept]
    if groups is None:
        return None
    g_list = [str(x) if x is not None else "" for x in list(groups)]
    if len(g_list) == len(docs_kept):
        return g_list
    phrase_ids = [str(d) for d in list(doc_ids or [])]
    if phrase_ids and len(g_list) == len(phrase_ids):
        first: dict[str, str] = {}
        for doc, grp in zip(phrase_ids, g_list):
            first.setdefault(doc, grp)
        return [first.get(d, "") for d in docs_kept]
    return None


def _doc_mds_spec(
    mds_coords: ArrayLike,
    doc_ids: Iterable[object],
    *,
    groups: Iterable[object] | None = None,
    doc_labels: Sequence[object] | None = None,
) -> dict:
    coords = np.asarray(mds_coords, float)
    docs = [str(d) for d in doc_ids]
    labels = (
        [str(x) for x in doc_labels]
        if doc_labels is not None and len(list(doc_labels)) == len(docs)
        else docs
    )
    if coords.ndim != 2 or coords.shape[0] != len(docs):
        return {"data": [], "layout": {"title": {"text": "Document MDS"}}}
    if coords.shape[1] < 2:
        padded = np.zeros((len(docs), 2))
        padded[:, : coords.shape[1]] = coords
        coords = padded
    grp = [
        str(g) if g is not None else ""
        for g in (list(groups) if groups is not None else [""] * len(docs))
    ]
    if len(grp) != len(docs):
        grp = [""] * len(docs)
    uniq: list[str] = []
    for g in grp:
        if g not in uniq:
            uniq.append(g)
    color_of = {
        g: _GROUP_PALETTE[i % len(_GROUP_PALETTE)] for i, g in enumerate(uniq)
    }
    traces = []
    for g in uniq:
        idx = [i for i, val in enumerate(grp) if val == g]
        traces.append(
            {
                "type": "scatter",
                "mode": "markers",
                "name": g or "document",
                "x": [float(coords[i, 0]) for i in idx],
                "y": [float(coords[i, 1]) for i in idx],
                "customdata": [
                    {"doc": docs[i], "group": grp[i], "label": labels[i]} for i in idx
                ],
                "marker": {"size": 10, "color": color_of[g]},
            }
        )
    return {
        "data": traces,
        "layout": {
            "title": {"text": "Document MDS"},
            "xaxis": {"title": "MDS1"},
            "yaxis": {"title": "MDS2"},
        },
    }


def _heatmap_spec(
    P: ArrayLike,
    doc_ids: Iterable[object],
    *,
    topic_labels: Mapping | None = None,
    doc_labels: Sequence[object] | None = None,
) -> dict:
    arr = np.asarray(P, float)
    docs = [str(d) for d in doc_ids]
    labels = (
        [str(x) for x in doc_labels]
        if doc_labels is not None and len(list(doc_labels)) == len(docs)
        else docs
    )
    x = _topic_names(topic_labels, int(arr.shape[1]) if arr.ndim == 2 else 0)
    return {
        "data": [
            {
                "type": "heatmap",
                "z": arr.tolist() if arr.ndim == 2 else [],
                "x": x,
                "y": labels,
                "customdata": [[{"doc": d} for _ in x] for d in docs],
            }
        ],
        "layout": {"title": {"text": "Lens share by chapter"}},
    }


def _radar_spec(
    P: ArrayLike,
    doc_ids: Iterable[object],
    *,
    topic_labels: Mapping | None = None,
    doc_labels: Sequence[object] | None = None,
) -> dict:
    arr = np.asarray(P, float)
    docs = [str(d) for d in doc_ids]
    labels = (
        [str(x) for x in doc_labels]
        if doc_labels is not None and len(list(doc_labels)) == len(docs)
        else docs
    )
    if arr.ndim != 2 or arr.shape[0] != len(docs) or arr.shape[1] == 0:
        return {"data": [], "layout": {"title": {"text": "Lens share by chapter"}}}
    theta = _topic_names(topic_labels, arr.shape[1])
    theta_loop = theta + theta[:1]
    traces = []
    for i, name in enumerate(labels):
        row = [float(v) for v in arr[i]]
        traces.append(
            {
                "type": "scatterpolar",
                "r": row + row[:1],
                "theta": theta_loop,
                "fill": "toself",
                "name": name,
            }
        )
    return {
        "data": traces,
        "layout": {"title": {"text": "Lens share by chapter"}},
    }


def _square_heatmap(
    distances: ArrayLike,
    ids: Iterable[object],
    *,
    title: str,
    labels: Sequence[object] | None = None,
) -> dict:
    arr = np.asarray(distances, float)
    docs = [str(d) for d in ids]
    disp = (
        [str(x) for x in labels]
        if labels is not None and len(list(labels)) == len(docs)
        else docs
    )
    return {
        "data": [
            {
                "type": "heatmap",
                "z": arr.tolist() if arr.ndim == 2 else [],
                "x": list(disp),
                "y": list(disp),
                "customdata": [[{"doc": d} for d in docs] for _ in docs],
            }
        ],
        "layout": {"title": {"text": title}},
    }


def _bars_spec(correlates: Sequence[Mapping]) -> dict:
    if not correlates:
        return {"data": [], "layout": {"title": {"text": "Axis correlates"}}}
    return {
        "data": [
            {
                "type": "bar",
                "x": [str(r.get("label", "")) for r in correlates],
                "y": [float(r.get("r", 0.0)) for r in correlates],
                "name": "r",
            }
        ],
        "layout": {"title": {"text": "Axis correlates"}},
    }


def run_document_distance_analysis(
    embeddings: ArrayLike,
    doc_ids: Sequence[object],
    responsibilities: ArrayLike,
    *,
    groups: Iterable[object] | None = None,
    doc_group: Mapping | None = None,
    topic_labels: Mapping | None = None,
    min_mass: float = 1.0,
    n_perm: int = 999,
    seed: int = 0,
    n_components: int = 2,
    group_field: str | None = None,
    cluster_ids: ArrayLike | None = None,
    doc_titles: Mapping | None = None,
    **_kwargs: object,
) -> tuple:
    """Façade: histograms → cost → EMD → MDS → tests → Plotly-like specs.

    When ``responsibilities`` are codebook-level (VQ), pass ``cluster_ids``
    (phrase → cluster) and phrase embeddings; membership is expanded via
    ``expand_vq_responsibilities``.
    """
    X = as_embedding_matrix(embeddings)
    R = _as_2d("responsibilities", responsibilities)
    if R.shape[0] != X.shape[0]:
        if cluster_ids_missing(cluster_ids):
            raise ValueError(
                f"responsibilities rows {R.shape[0]} != embeddings {X.shape[0]}; "
                "pass cluster_ids from the VQ codebook to expand QR"
            )
        if isinstance(cluster_ids, str):
            cluster_ids = json.loads(cluster_ids)
        # ty: cluster_ids_missing has ruled out None.
        R = expand_vq_responsibilities(cluster_ids, R)  # ty: ignore[invalid-argument-type]
        if R.shape[0] != X.shape[0]:
            raise ValueError(
                f"expanded responsibilities rows {R.shape[0]} != "
                f"embeddings {X.shape[0]}"
            )
    min_mass = _as_float_knob(min_mass, 1.0)
    P, docs, mass = document_soft_topic_distributions(
        doc_ids, R, min_mass=min_mass
    )
    display = [chapter_display_name(d, doc_titles) for d in docs]
    means = topic_means_from_responsibilities(X, R)
    cost = cosine_ground_cost(means)
    note = ""
    # A missing POT raises here: zeros would look like a result and be saved.
    D = emd_distance_matrix(P, cost) if len(docs) else np.zeros((0, 0))
    mds = classical_mds(D, n_components=int(n_components))
    group_labels = _groups_for_docs(
        docs,
        groups=groups,
        doc_ids=doc_ids,
        doc_group=doc_group,
        group_field=group_field,
        display_names=display,
    )
    perm_res: dict[str, Any] = {}
    disp_res: dict[str, Any] = {}
    correlates: list[dict[str, Any]] = []
    n_groups = len({g for g in (group_labels or []) if g != ""})
    chapter_color = str(group_field or "").strip().lower() in {
        "chapter",
        "doc",
        "document",
        "doc_id",
        "filename",
    }
    if chapter_color and group_labels and n_groups >= len(docs):
        note = (
            "Colour is by chapter (one document per group). PERMANOVA is "
            "not identified; read the chapter × lens heatmap and radar."
        )
    elif group_labels and len(docs):
        perm_res = permanova(D, group_labels, n_perm=n_perm, seed=seed)
        disp_res = permdisp(D, group_labels, n_perm=n_perm, seed=seed)
        correlates = axis_correlates(mds["coords"], P, topic_labels=topic_labels)
    elif group_labels is None:
        note = (
            "No group labels: pack a `groups` array or join `doc_group`. "
            f"group_field={group_field!r}."
        )
    md = distance_tests_markdown(perm_res, disp_res, correlates, note=note)

    mds_spec = _doc_mds_spec(
        mds["coords"], docs, groups=group_labels, doc_labels=display
    )
    heat_spec = _heatmap_spec(
        P, docs, topic_labels=topic_labels, doc_labels=display
    )
    radar_spec = _radar_spec(
        P, docs, topic_labels=topic_labels, doc_labels=display
    )
    emd_spec = _square_heatmap(D, docs, title="EMD distances", labels=display)
    cost_spec = _square_heatmap(
        cost,
        _topic_names(topic_labels, int(cost.shape[0]) if cost.ndim == 2 else 0),
        title="Ground cost",
    )
    bars_spec = _bars_spec(correlates)

    return (
        _jsonable(P),
        _jsonable(means),
        _jsonable(mass),
        list(docs),
        _jsonable(cost),
        _jsonable(D),
        _jsonable(mds["coords"]),
        _jsonable(mds["explained"]),
        _jsonable(perm_res),
        _jsonable(disp_res),
        _jsonable(correlates),
        md,
        _jsonable(mds_spec),
        _jsonable(heat_spec),
        _jsonable(emd_spec),
        _jsonable(bars_spec),
        _jsonable(radar_spec),
        _jsonable(cost_spec),
    )
