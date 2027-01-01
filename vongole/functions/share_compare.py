"""Document-weighted format/basis share compare (CIP-0002 Wave 2).

Ported from referia ``assess.compute.compare`` as free functions. Requires numpy.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

from vongole.functions.compare import EXPERIENCE_BASES, _jsonable, _md_table

__all__ = [
    "DEFAULT_BASIS_VALUES",
    "PROFESSIONAL_BASIS",
    "jsd",
    "run_basis_share_compare",
    "run_format_share_compare",
]

DEFAULT_BASIS_VALUES = [
    "personal_experience",
    "others_experience",
    "professional_knowledge",
    "principle",
    "public_example",
    "project_materials",
    "unclear",
]

PROFESSIONAL_BASIS = "professional_knowledge"


def jsd(p: ArrayLike, q: ArrayLike) -> float:
    """Jensen–Shannon divergence (base 2, 0–1) between two distributions."""
    p = np.asarray(p, float).ravel()
    q = np.asarray(q, float).ravel()
    p = p / p.sum()
    q = q / q.sum()
    m = (p + q) / 2

    def kl(a: np.ndarray, b: np.ndarray) -> float:
        mask = a > 0
        return float(np.sum(a[mask] * np.log2(a[mask] / b[mask])))

    return 0.5 * kl(p, m) + 0.5 * kl(q, m)


def _as_int(value: Any, default: int) -> int:
    if value is None or value == "":
        return int(default)
    try:
        f = float(value)
    except (TypeError, ValueError):
        return int(default)
    if not np.isfinite(f):
        return int(default)
    return int(f)


def _topic_names(labels: Mapping | None, n: int) -> list[str]:
    if not labels:
        return [f"T{i}" for i in range(n)]
    out = []
    for i in range(n):
        key = f"T{i}"
        out.append(str(labels.get(key, labels.get(i, labels.get(str(i), key)))))
    return out


def _cluster_ids_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        if not value.strip():
            return True
        try:
            import json

            value = json.loads(value)
        except Exception:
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


def _expand_vq_responsibilities(
    cluster_ids: ArrayLike, codebook_responsibilities: ArrayLike
) -> np.ndarray:
    ids = np.asarray(cluster_ids, dtype=int).ravel()
    R = np.asarray(codebook_responsibilities, dtype=float)
    if R.ndim != 2:
        raise ValueError(f"codebook responsibilities must be 2-D, got shape {R.shape}")
    if ids.size == 0:
        raise ValueError("cluster_ids must be non-empty")
    if int(ids.min()) < 0 or int(ids.max()) >= R.shape[0]:
        raise ValueError(
            f"cluster_ids range [{int(ids.min())}, {int(ids.max())}] is "
            f"outside codebook rows {R.shape[0]}"
        )
    return R[ids]


def _phrase_r(responsibilities: ArrayLike, cluster_ids: ArrayLike | None) -> np.ndarray:
    R = np.asarray(responsibilities, dtype=float)
    if R.ndim != 2:
        raise ValueError(f"responsibilities must be 2-D, got {R.shape}")
    if _cluster_ids_missing(cluster_ids):
        return R
    if isinstance(cluster_ids, str):
        import json

        cluster_ids = json.loads(cluster_ids)
    # ty: _cluster_ids_missing has ruled out None.
    return _expand_vq_responsibilities(cluster_ids, R)  # ty: ignore[invalid-argument-type]


def _document_soft_topic_distributions(
    doc_ids: Sequence,
    responsibilities: ArrayLike,
    *,
    min_mass: float = 50.0,
) -> tuple[np.ndarray, list[str], list[float]]:
    R = np.asarray(responsibilities, dtype=float)
    if R.ndim != 2:
        raise ValueError(f"responsibilities must be 2-D, got shape {R.shape}")
    R = np.nan_to_num(R, nan=0.0, posinf=0.0, neginf=0.0)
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


def _first_group_per_doc(
    doc_ids: Sequence, groups: Sequence | None
) -> dict[str, str]:
    first: dict[str, str] = {}
    if groups is None:
        return first
    for doc, grp in zip(doc_ids, groups):
        first.setdefault(str(doc), str(grp) if grp is not None else "")
    return first


def _bootstrap_means(
    rows: np.ndarray, rng: np.random.Generator, reps: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = len(rows)
    if n == 0:
        z = np.zeros(rows.shape[1] if rows.ndim == 2 else 0)
        return z, z, z
    mean = rows.mean(0) * 100
    idx = rng.integers(0, n, size=(reps, n))
    boot = rows[idx].mean(1) * 100
    lo = np.percentile(boot, 2.5, axis=0)
    hi = np.percentile(boot, 97.5, axis=0)
    return mean, lo, hi


def _doc_kind_matrix(
    by_doc: dict[str, list[str]], docs: Sequence[str], values: Sequence[str]
) -> np.ndarray:
    mat = []
    for doc in docs:
        counts = {v: 0.0 for v in values}
        for k in by_doc[doc]:
            if k in counts:
                counts[k] += 1
        total = sum(counts.values()) or 1.0
        mat.append([counts[v] / total for v in values])
    return np.asarray(mat, float)


def _type_rows(
    doc_ids: Sequence,
    groups: Sequence | None,
    kinds: Sequence | None,
    *,
    values: Sequence[str],
    rng: np.random.Generator,
    reps: int,
    min_gap: float,
) -> list[dict]:
    if not kinds:
        return []
    by_doc: dict[str, list[str]] = defaultdict(list)
    grp = _first_group_per_doc(doc_ids, groups)
    for doc, kind in zip(doc_ids, kinds):
        if kind is None or str(kind) == "":
            continue
        by_doc[str(doc)].append(str(kind))
    group_docs: dict[str, list[str]] = defaultdict(list)
    for doc in by_doc:
        g = grp.get(doc, "")
        if g:
            group_docs[g].append(doc)
    names = sorted(group_docs)
    if not names:
        return []
    stats: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
    for g in names:
        docs = group_docs[g]
        arr = _doc_kind_matrix(by_doc, docs, values)
        mean, lo, hi = _bootstrap_means(arr, rng, reps)
        idx = rng.integers(0, len(arr), size=(reps, len(arr)))
        boot = arr[idx].mean(1) * 100
        stats[g] = (mean, lo, hi, boot)
    rows = []
    for i, val in enumerate(values):
        row: dict[str, Any] = {"value": val}
        for g in names:
            docs = group_docs[g]
            mean, lo, hi, _boot = stats[g]
            row[f"{g}_pct"] = float(mean[i])
            row[f"{g}_lo"] = float(lo[i])
            row[f"{g}_hi"] = float(hi[i])
            row[f"docs_{g}"] = len(docs)
        if len(names) == 2:
            g0, g1 = names[0], names[1]
            d = stats[g1][3][:, i] - stats[g0][3][:, i]
            row["difference"] = row[f"{g1}_pct"] - row[f"{g0}_pct"]
            row["diff_lo"] = float(np.percentile(d, 2.5))
            row["diff_hi"] = float(np.percentile(d, 97.5))
            row["clear"] = bool(
                ((row["diff_lo"] > 0) or (row["diff_hi"] < 0))
                and abs(row["difference"]) >= min_gap
            )
        rows.append(row)
    return rows


def run_format_share_compare(
    doc_ids: Iterable[object],
    responsibilities: ArrayLike,
    *,
    groups: Sequence[object] | None = None,
    cluster_ids: ArrayLike | None = None,
    kinds: Sequence[object] | None = None,
    topic_labels: Mapping | None = None,
    min_mass: float = 1.0,
    n_boot: int = 2000,
    seed: int = 42,
    min_gap: float = 3.0,
    type_values: Sequence[str] | None = None,
    **_kwargs: object,
) -> tuple:
    """Document-weighted type mix, lens mix, and JSD."""
    R = _phrase_r(responsibilities, cluster_ids)
    ids = [str(d) for d in list(doc_ids)]
    if len(ids) != R.shape[0]:
        raise ValueError(
            f"doc_ids length {len(ids)} != responsibilities rows {R.shape[0]}"
        )
    min_mass = float(min_mass) if min_mass not in (None, "") else 1.0
    n_boot = _as_int(n_boot, 2000)
    seed = _as_int(seed, 42)
    min_gap = float(min_gap) if min_gap not in (None, "") else 3.0
    rng = np.random.default_rng(seed)

    P, docs, _mass = _document_soft_topic_distributions(
        ids, R, min_mass=min_mass
    )
    names = _topic_names(topic_labels, P.shape[1] if P.size else R.shape[1])
    grp_map = _first_group_per_doc(ids, groups)
    doc_groups = [grp_map.get(d, "") for d in docs]

    lens_mix: list[dict] = []
    jsd_value = None
    note = ""
    unique_g = [g for g in dict.fromkeys(doc_groups) if g]
    preferred = [g for g in ("chatbot", "workshop") if g in unique_g]
    if len(preferred) == len(unique_g):
        unique_g = preferred
    if len(docs) and unique_g:
        boots: dict[str, np.ndarray] = {}
        means: dict[str, np.ndarray] = {}
        los: dict[str, np.ndarray] = {}
        his: dict[str, np.ndarray] = {}
        ndocs: dict[str, int] = {}
        for g in unique_g:
            mask = np.array([dg == g for dg in doc_groups])
            rows = P[mask]
            mean, lo, hi = _bootstrap_means(rows, rng, n_boot)
            means[g] = mean
            los[g] = lo
            his[g] = hi
            ndocs[g] = int(mask.sum())
            idx = rng.integers(0, len(rows), size=(n_boot, len(rows)))
            boots[g] = rows[idx].mean(1) * 100
        if len(unique_g) == 2:
            g0, g1 = unique_g[0], unique_g[1]
            for i, name in enumerate(names):
                d = boots[g1][:, i] - boots[g0][:, i]
                diff = float(means[g1][i] - means[g0][i])
                dlo = float(np.percentile(d, 2.5))
                dhi = float(np.percentile(d, 97.5))
                lens_mix.append(
                    {
                        "lens": name,
                        f"{g0}_pct": float(means[g0][i]),
                        f"{g0}_lo": float(los[g0][i]),
                        f"{g0}_hi": float(his[g0][i]),
                        f"{g1}_pct": float(means[g1][i]),
                        f"{g1}_lo": float(los[g1][i]),
                        f"{g1}_hi": float(his[g1][i]),
                        f"docs_{g0}": ndocs[g0],
                        f"docs_{g1}": ndocs[g1],
                        "difference": diff,
                        "diff_lo": dlo,
                        "diff_hi": dhi,
                        "clear": bool(
                            ((dlo > 0) or (dhi < 0)) and abs(diff) >= min_gap
                        ),
                    }
                )
            p = means[unique_g[0]] / 100.0
            q = means[unique_g[1]] / 100.0
            jsd_value = float(jsd(p, q))
        else:
            g = unique_g[0]
            for i, name in enumerate(names):
                lens_mix.append(
                    {
                        "lens": name,
                        f"{g}_pct": float(means[g][i]),
                        f"{g}_lo": float(los[g][i]),
                        f"{g}_hi": float(his[g][i]),
                        f"docs_{g}": ndocs[g],
                    }
                )
    elif not docs:
        note = "No documents passed min mass."
    else:
        note = "No group labels on packed `groups`."

    type_values = list(type_values or ["concern", "benefit", "condition"])
    type_mix = _type_rows(
        ids,
        groups,
        kinds,
        values=type_values,
        rng=rng,
        reps=n_boot,
        min_gap=min_gap,
    )
    if not type_mix:
        note = (note + "\n" if note else "") + (
            "No phrase kinds: pack `kinds` or load `phrases.yml` for CBC."
        )

    type_cols = [("Type", "value")]
    lens_cols = [("Lens", "lens")]
    for g in unique_g:
        type_cols.append((f"{g} %", f"{g}_pct"))
        lens_cols.append((f"{g} %", f"{g}_pct"))
    if len(unique_g) == 2:
        type_cols += [("w−c", "difference"), ("clear", "clear")]
        lens_cols += [("w−c", "difference"), ("clear", "clear")]

    type_md = _md_table(type_mix, type_cols) if type_mix else "_No type mix._"
    lens_md = _md_table(lens_mix, lens_cols) if lens_mix else "_No lens mix._"
    if jsd_value is None:
        jsd_md = note or "JSD needs two format groups."
    else:
        jsd_md = (
            f"**Jensen–Shannon divergence** (base 2, 0–1) between the "
            f"document-mean lens profiles of **{unique_g[0]}** and "
            f"**{unique_g[1]}** is **{jsd_value:.4f}**."
        )
        if note:
            jsd_md += f"\n\n{note}"

    return (
        _jsonable(type_mix),
        _jsonable(lens_mix),
        jsd_value,
        type_md,
        lens_md,
        jsd_md,
        _jsonable({g: doc_groups.count(g) for g in unique_g}),
    )


def run_basis_share_compare(
    bases: Sequence[object] | None = None,
    formats: Sequence[object] | None = None,
    doc_ids: Sequence[object] | None = None,
    *,
    groups: Iterable[object] | None = None,
    experience_bases: Sequence[str] | None = None,
    professional_basis: str = PROFESSIONAL_BASIS,
    basis_values: Sequence[str] | None = None,
    n_boot: int = 2000,
    seed: int = 42,
    min_gap: float = 3.0,
    **_kwargs: object,
) -> tuple:
    """Document-weighted Part B basis shares by format."""
    bases = list(bases or [])
    fmts = list(groups if groups is not None else (formats or []))
    docs = list(doc_ids or [])
    n = len(bases)
    if not n or len(fmts) != n or len(docs) != n:
        empty_md = "_No coded grounds: provide aligned bases/formats/doc_ids._"
        return [], [], empty_md, empty_md, {}

    exp_set = {
        str(b)
        for b in (
            experience_bases if experience_bases is not None else EXPERIENCE_BASES
        )
    }
    values = list(basis_values or DEFAULT_BASIS_VALUES)
    present = sorted({str(b) for b in bases if b is not None and str(b)})
    for v in present:
        if v not in values:
            values.append(v)

    n_boot = max(1, _as_int(n_boot, 2000))
    seed = _as_int(seed, 42)
    min_gap = float(min_gap) if min_gap is not None else 3.0
    rng = np.random.default_rng(seed)

    basis_mix = _type_rows(
        docs,
        fmts,
        [str(b) if b is not None else "" for b in bases],
        values=values,
        rng=rng,
        reps=n_boot,
        min_gap=min_gap,
    )

    exp_labels = [
        "experience" if str(b) in exp_set else "other" for b in bases
    ]
    prof_labels = [
        "professional" if str(b) == str(professional_basis) else "other"
        for b in bases
    ]
    exp_rows = [
        r
        for r in _type_rows(
            docs,
            fmts,
            exp_labels,
            values=["experience", "other"],
            rng=rng,
            reps=n_boot,
            min_gap=min_gap,
        )
        if r.get("value") == "experience"
    ]
    prof_rows = [
        r
        for r in _type_rows(
            docs,
            fmts,
            prof_labels,
            values=["professional", "other"],
            rng=rng,
            reps=n_boot,
            min_gap=min_gap,
        )
        if r.get("value") == "professional"
    ]
    experience_gap: list[dict] = []
    for row in exp_rows:
        experience_gap.append({**row, "measure": "experience"})
    for row in prof_rows:
        experience_gap.append({**row, "measure": "professional"})

    unique_g = sorted({str(g) for g in fmts if g is not None and str(g)})
    basis_cols = [("Basis", "value")]
    gap_cols = [("Measure", "measure")]
    for g in unique_g:
        basis_cols.append((f"{g} %", f"{g}_pct"))
        gap_cols.append((f"{g} %", f"{g}_pct"))
    if len(unique_g) == 2:
        basis_cols += [("w−c", "difference"), ("clear", "clear")]
        gap_cols += [("w−c", "difference"), ("clear", "clear")]

    basis_mix_md = (
        _md_table(basis_mix, basis_cols) if basis_mix else "_No basis mix._"
    )
    experience_gap_md = (
        _md_table(experience_gap, gap_cols)
        if experience_gap
        else "_No experience / professional gap._"
    )

    n_docs: dict[str, int] = {}
    if basis_mix:
        for g in unique_g:
            key = f"docs_{g}"
            if key in basis_mix[0]:
                n_docs[g] = int(basis_mix[0][key])

    return (
        _jsonable(basis_mix),
        _jsonable(experience_gap),
        basis_mix_md,
        experience_gap_md,
        _jsonable(n_docs),
    )
