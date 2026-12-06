"""YAML-facing grain catalogue subject functions (CIP-0005 Phase 1).

Coercion helpers live here — core modules take typed scalars/arrays only.
"""

from __future__ import annotations

import hashlib
from typing import Any, Optional, Sequence

import numpy as np

from ..catalogue import (
    as_embedding_matrix as _as_embedding_matrix,
    format_topic_tree_markdown,
    phrase_list as _phrase_list,
    responsibilities_present as _responsibilities_present,
    topic_keys,
    topic_parent_map as _topic_parent_map,
)
from ..fit import require_soft_method

from .diagnostics import profile_topic_sigma2, topic_fit_diagnostics
from .em import mppca_fit
from .geometry import rebuild_uq_by_topic
from .ppca import DEFAULT_EM_ACCEPT, DEFAULT_TOPIC_SIGMA2
from .split import propose_split
from .types import as_fit_dict

def _coerce_float(value: Any, default: float) -> float:
    """Return a finite float; missing/NaN/unparseable → *default*."""
    if value is None or value == "":
        return float(default)
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return float(default)
    if parsed != parsed:  # NaN
        return float(default)
    return parsed


def _coerce_int(value: Any, default: int) -> int:
    """Return an int; missing/NaN/unparseable → *default*."""
    if value is None or value == "":
        return int(default)
    try:
        parsed = int(float(value))
    except (TypeError, ValueError):
        return int(default)
    return parsed

def subject_grain_seed_fit(
    embeddings,
    phrases=None,
    sigma2: float | None = None,
    sigma2_mode: str = "fixed",
    em_accept: int = 40,
    k: int = 1,
    force_refit: bool = False,
    responsibilities=None,
    uq_by_topic=None,
    uq_spec=None,
    topic_keys_existing=None,
    topic_labels=None,
    topic_parent=None,
    topic_tree=None,
    focus_topic=None,
    seed: int = 0,
    row_weights=None,
    **_kwargs,
):
    """k=1 (or k) MPPCA seed on a packed corpus row (CIP-0015).

    Skip-if-already-fit is a field check on ``responsibilities`` when
    ``force_refit`` is false **and** ``R`` rows match the current
    embeddings (CIP-001A codebook vs leftover phrase-level scores).
    Returns
    ``(responsibilities, uq_by_topic, uq_spec, topic_keys, topic_labels,
    topic_parent, topic_tree, focus_topic)``.
    """
    X = _as_embedding_matrix(embeddings)
    if X.ndim != 2:
        raise ValueError(
            f"subject_grain_seed_fit embeddings must be 2-D, got shape {X.shape}"
        )
    if not force_refit and _responsibilities_present(responsibilities):
        R_exist = np.asarray(responsibilities, float)
        if R_exist.ndim == 2 and R_exist.shape[0] == X.shape[0]:
            existing_keys = topic_keys_existing or _kwargs.get("topic_keys")
            keys = [str(x) for x in (existing_keys or topic_keys(
                R_exist.shape[1]
            ))]
            focus = str(focus_topic) if focus_topic not in (None, "") else keys[0]
            labels = dict(topic_labels) if isinstance(topic_labels, dict) else {
                key: f"Topic {i}" for i, key in enumerate(keys)
            }
            parent = _topic_parent_map(topic_parent, keys)
            tree = topic_tree or format_topic_tree_markdown(
                keys, labels, parent, focus, responsibilities=responsibilities
            )
            uq_map = uq_by_topic if isinstance(uq_by_topic, dict) else {}
            spec = uq_spec if isinstance(uq_spec, dict) else (
                uq_map.get(focus) or next(iter(uq_map.values()), {})
            )
            return (
                responsibilities,
                uq_map,
                spec,
                keys,
                labels,
                parent,
                tree,
                focus,
            )
    k = int(k) if k is not None else 1
    max_iter = int(em_accept) if em_accept is not None else 40
    mode = str(sigma2_mode or "fixed").strip().lower()
    weights = row_weights
    if mode == "profile":
        profiled = profile_topic_sigma2(
            X, k, seed=int(seed), max_iter=max_iter, row_weights=weights
        )
        fit = profiled["fit"]
        s2 = float(profiled["sigma2"])
    else:
        s2 = float(sigma2) if sigma2 not in (None, "") else DEFAULT_TOPIC_SIGMA2
        fit = mppca_fit(
            X,
            k,
            sigma2=s2,
            seed=int(seed),
            max_iter=max_iter,
            row_weights=weights,
        )
        s2 = float(fit["sigma2"])

    R = np.asarray(fit["responsibilities"], float)
    keys = topic_keys(R.shape[1])
    phrase_list = _phrase_list(phrases, X.shape[0])
    uq_map = rebuild_uq_by_topic(
        X,
        R,
        phrases=phrase_list,
        sigma2=s2,
        component_fits=fit.get("component_fits"),
    )
    focus = keys[0]
    labels = {key: f"Topic {i}" for i, key in enumerate(keys)}
    parent = {key: None for key in keys}
    tree = format_topic_tree_markdown(
        keys, labels, parent, focus, responsibilities=R
    )
    spec = uq_map.get(focus) or next(iter(uq_map.values()), {})
    return (
        R.tolist(),
        uq_map,
        spec,
        keys,
        labels,
        parent,
        tree,
        focus,
    )


def _topic_index(keys: Sequence[str], focus_topic: Any) -> int:
    key = str(focus_topic) if focus_topic is not None else ""
    if key in keys:
        return list(keys).index(key)
    # Accept bare integers / "0"
    try:
        idx = int(key.replace("T", ""))
        if 0 <= idx < len(keys):
            return idx
    except ValueError:
        pass
    return 0


# Propose / confirm / undo: controls (σ², em_*) are inputs only; catalogue
# fields (responsibilities, topic_keys, topic_parent, uq_*, pending_*,
# split_undo) are writes.  ``topic_parent`` is the living genealogy map
# (multilogue ``parent_of``) — not an ephemeral return scrap.


def _remap_topic_parent(
    old_map: dict[str, str | None],
    keys_old: Sequence[str],
    keys_new: Sequence[str],
    focus_idx: int,
    child_keys: Sequence[str],
    parent_label: str,
) -> dict[str, str | None]:
    """Remap ``topic_parent`` after a split (same index shift as multilogue)."""
    n_ch = len(child_keys)
    new_map: dict[str, str | None] = {}
    for old_i, old_key in enumerate(keys_old):
        if old_i == focus_idx:
            continue
        if old_i < focus_idx:
            new_key = keys_new[old_i]
        else:
            new_key = keys_new[old_i + n_ch - 1]
        new_map[str(new_key)] = old_map.get(str(old_key))
    for ck in child_keys:
        new_map[str(ck)] = parent_label
    return new_map


def subject_grain_propose_split(
    embeddings: Any,
    responsibilities: Any,
    phrases: Any = None,
    focus_topic: Any = "T0",
    sigma2: float = 0.05,
    em_accept: int = 40,
    mass_threshold: float = 0.05,
    n_children: int = 2,
    topic_labels: Any = None,
    topic_parent: Any = None,
    seed: int = 0,
    cluster_method: Any = "mppca",
    **_kwargs,
) -> tuple:
    """Propose a soft split: apply geometry + overlay; leave Confirm/Undo open.

    Reads ``sigma2`` / ``em_accept`` as EM *controls* (does not write them).
    Writes catalogue geometry (including ``topic_parent`` genealogy and a
    derived ``topic_tree`` Markdown view) plus ``pending_proposal`` /
    ``split_undo``.

    Returns
    -------
    tuple
        ``(uq_spec, uq_by_topic, topic_keys, responsibilities, focus_topic,
        topic_labels, topic_parent, topic_tree, pending_proposal, split_undo)``.
    """
    require_soft_method(cluster_method)
    X = _as_embedding_matrix(embeddings)
    R = np.asarray(responsibilities, dtype=float)
    s2 = _coerce_float(sigma2, DEFAULT_TOPIC_SIGMA2)
    em_iters = max(1, _coerce_int(em_accept, DEFAULT_EM_ACCEPT))
    phrase_list = _phrase_list(phrases, len(X))
    keys = topic_keys(R.shape[1])
    focus_idx = _topic_index(keys, focus_topic)
    parent_key = keys[focus_idx]
    labels_in: dict[str, str] = {}
    if isinstance(topic_labels, dict):
        labels_in = {str(k): str(v) for k, v in topic_labels.items()}
    parent_in = _topic_parent_map(topic_parent, keys)

    # Snapshot catalogue only (no controls) so Undo cannot clobber σ² etc.
    cfs = [fit_weighted_ppca(X, R[:, j], s2) for j in range(R.shape[1])]
    uq_before = rebuild_uq_by_topic(
        X, R, phrases=phrase_list, sigma2=s2, component_fits=cfs
    )
    focus_before = parent_key if parent_key in uq_before else next(
        iter(uq_before), parent_key
    )
    split_undo = {
        "topic_keys": list(keys),
        "responsibilities": R.tolist(),
        "focus_topic": focus_before,
        "topic_labels": dict(labels_in),
        "topic_parent": dict(parent_in),
        "uq_spec": uq_before.get(focus_before),
        "uq_by_topic": uq_before,
    }

    out = propose_split(
        X,
        {"responsibilities": R, "sigma2": s2, "component_fits": cfs},
        focus_idx,
        n_children=int(n_children),
        seed=int(seed),
        mass_threshold=float(mass_threshold),
        max_iter=em_iters,
    )
    new_fit = out["fit"]
    R_new = np.asarray(new_fit["responsibilities"], float)
    keys_new = topic_keys(R_new.shape[1])
    n_ch = int(n_children)
    labels_out: dict[str, str] = {}
    for old_i, old_key in enumerate(keys):
        if old_i < focus_idx:
            labels_out[keys_new[old_i]] = labels_in.get(
                old_key, f"Topic {old_i}"
            )
        elif old_i > focus_idx:
            labels_out[keys_new[old_i + n_ch - 1]] = labels_in.get(
                old_key, f"Topic {old_i}"
            )
    parent_label = labels_in.get(parent_key, parent_key)
    # Soft split replaces the parent topic with its children, so the parent
    # label is no longer a live topic. Drop provisional seeds (``Topic N``)
    # immediately; keep named parents for a virtual tree header.
    from .topic_naming import (
        _is_provisional_label,
        _prune_ghost_parents,
        _short_parent_for_placeholder,
    )

    # Never nest «…» → (unnamed N) into another Propose placeholder.
    parent_display = _short_parent_for_placeholder(parent_label, parent_key)
    child_keys = [keys_new[int(c)] for c in out["dirty"]]
    child_labels = []
    for t, child_id in enumerate(out["dirty"]):
        lab = f"«{parent_display}» → (unnamed {t})"
        labels_out[keys_new[child_id]] = lab
        child_labels.append(lab)
    # Genealogy keeps the full named parent when available; provisional
    # parents are cleared below rather than stored as nested placeholders.
    parent_for_tree = (
        parent_label
        if not _is_provisional_label(parent_label, parent_key)
        else parent_display
    )
    parent_out = _remap_topic_parent(
        parent_in, keys, keys_new, focus_idx, child_keys, parent_for_tree
    )

    if _is_provisional_label(parent_label, parent_key):
        for ck in child_keys:
            parent_out[str(ck)] = None
    else:
        parent_out = _prune_ghost_parents(parent_out, labels_out)

    # Per-topic planes for Confirm; overlay shown while pending.
    planes_after_accept = rebuild_uq_by_topic(
        X,
        R_new,
        phrases=phrase_list,
        sigma2=s2,
        component_fits=new_fit.get("component_fits"),
    )
    parent_cf = out.get("parent_component_fit")
    child_cfs = list((out.get("local_fit") or {}).get("component_fits") or [])
    focus_new = child_keys[0]
    proposed = None
    if parent_cf is not None and child_cfs:
        from ..figures import proposed_split_plotly_spec
        proposed = proposed_split_plotly_spec(
            X,
            parent_mass=out["parent_mass"],
            parent_component_fit=parent_cf,
            child_component_fits=child_cfs,
            responsibilities=R_new,
            phrases=phrase_list,
            child_labels=child_labels,
            parent_label=parent_display,
            sigma2=s2,
        )
    if proposed is None:
        proposed = planes_after_accept.get(focus_new) or next(
            iter(planes_after_accept.values()), {}
        )
    # figure_source(key=child) must show overlay while pending.
    uq_by_topic = dict(planes_after_accept)
    for ck in child_keys:
        uq_by_topic[ck] = proposed
    # Seal metadata for Confirm; genealogy already applied in topic_parent.
    he = out.get("history_entry") if isinstance(out.get("history_entry"), dict) else {}
    pending_proposal = {
        "kind": "split",
        "accepted": False,
        "parent": parent_key,
        "parent_label": parent_display,
        "children": child_keys,
        "k_before": len(keys),
        "k_after": len(keys_new),
        "focus": focus_new,
        "planes_after_accept": planes_after_accept,
        "history_entry": {
            "action": "split",
            "parent": parent_key,
            "parent_label": parent_display,
            "children": list(child_keys),
            "k_before": len(keys),
            "k_after": len(keys_new),
            **{k: he[k] for k in (
                "n_children",
                "child_order_by_mass",
                "local_seed",
                "child_mass_min_frac",
            ) if k in he},
        },
    }
    tree = format_topic_tree_markdown(
        keys_new,
        labels_out,
        parent_out,
        focus_new,
        responsibilities=R_new,
        mass_threshold=float(mass_threshold),
    )
    return (
        proposed,
        uq_by_topic,
        keys_new,
        R_new.tolist(),
        focus_new,
        labels_out,
        parent_out,
        tree,
        pending_proposal,
        split_undo,
    )


def subject_grain_confirm_split(
    pending_proposal: Any = None,
) -> tuple:
    """Seal a proposed split: overlay → per-topic planes; clear pending/undo.

    Does not touch EM controls.

    Returns
    -------
    tuple
        ``(uq_spec, uq_by_topic, pending_proposal, split_undo)``.
    """
    if not isinstance(pending_proposal, dict) or not pending_proposal:
        return (None, None, None, None)
    planes = pending_proposal.get("planes_after_accept")
    focus = pending_proposal.get("focus")
    if not isinstance(planes, dict) or not planes:
        return (None, None, None, None)
    uq_spec = planes.get(focus) if focus is not None else None
    if uq_spec is None:
        uq_spec = next(iter(planes.values()), {})
    return (uq_spec, planes, None, None)


def subject_grain_undo_split(
    split_undo: Any = None,
    embeddings: Any = None,
    phrases: Any = None,
    sigma2: Any = None,
) -> tuple:
    """Reject a proposed split: restore catalogue geometry; clear pending/undo.

    Restores responsibilities / keys / labels / focus / ``topic_parent`` from
    ``split_undo``.  Redraws planes with the *live* ``sigma2`` control when
    embeddings are supplied — never writes ``sigma2`` itself.  Regenerates
    the derived ``topic_tree`` view.

    Returns
    -------
    tuple
        ``(uq_spec, uq_by_topic, topic_keys, responsibilities, focus_topic,
        topic_labels, topic_parent, topic_tree, pending_proposal, split_undo)``
        — last two cleared.
    """
    if not isinstance(split_undo, dict) or not split_undo:
        raise ValueError("No split_undo snapshot — nothing to reject.")
    keys = list(split_undo.get("topic_keys") or [])
    R = split_undo.get("responsibilities")
    focus = split_undo.get("focus_topic") or (keys[0] if keys else "T0")
    labels = split_undo.get("topic_labels") or {}
    parent_map = _topic_parent_map(split_undo.get("topic_parent"), keys)

    uq_by_topic = split_undo.get("uq_by_topic") or {}
    uq_spec = split_undo.get("uq_spec")
    # Prefer a fresh redraw at the live control σ² when we have embeddings.
    if embeddings is not None and R is not None and sigma2 is not None:
        try:
            X = _as_embedding_matrix(embeddings)
            R_arr = np.asarray(R, dtype=float)
            s2 = float(sigma2)
            if X.ndim == 2 and R_arr.ndim == 2 and R_arr.shape[0] == len(X):
                phrase_list = _phrase_list(phrases, len(X))
                uq_by_topic = rebuild_uq_by_topic(
                    X, R_arr, phrases=phrase_list, sigma2=s2
                )
                uq_spec = uq_by_topic.get(focus) or next(
                    iter(uq_by_topic.values()), {}
                )
        except (TypeError, ValueError):
            pass
    if uq_spec is None and isinstance(uq_by_topic, dict) and uq_by_topic:
        uq_spec = uq_by_topic.get(focus) or next(iter(uq_by_topic.values()), {})
    tree = format_topic_tree_markdown(
        keys, labels, parent_map, focus, responsibilities=R
    )
    return (
        uq_spec,
        uq_by_topic,
        keys,
        R,
        focus,
        labels,
        parent_map,
        tree,
        None,
        None,
    )
