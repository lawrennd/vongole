"""YAML-facing grain catalogue adapters over transitions (CIP-0005 Phase 3–4).

Adapters return name→value mappings for lynguine named multi-output
(CIP-001F). Argument coercion and skip-if-unchanged memoisation live in the
engine; ``force_refit`` remains an accepted unused argument for one alpha.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, MutableMapping, Sequence
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

from ..fit import require_soft_method
from ..topic_naming import (
    _is_provisional_label,
    _prune_ghost_parents,
    _short_parent_for_placeholder,
)
from ..transitions import (
    TopicCatalogue,
    grain_propose_split,
    grain_seed,
    topic_local_planes,
    topic_tree_markdown,
)
from ..transitions.helpers import as_embedding_matrix as _as_embedding_matrix
from ..transitions.helpers import phrase_list as _phrase_list
from ..transitions.helpers import topic_keys
from ..transitions.helpers import topic_parent_map as _topic_parent_map
from .diagnostics import profile_topic_sigma2
from .geometry import rebuild_uq_by_topic
from .ppca import DEFAULT_EM_ACCEPT, DEFAULT_TOPIC_SIGMA2, fit_weighted_ppca
from .types import as_fit_dict

# Stable output field names (CIP-0005 Phase 3 / CIP-001F named multi-output).
SEED_FIT_FIELDS: tuple[str, ...] = (
    "responsibilities",
    "uq_by_topic",
    "uq_spec",
    "topic_keys",
    "topic_labels",
    "topic_parent",
    "topic_tree",
    "focus_topic",
)
PROPOSE_UNDO_FIELDS: tuple[str, ...] = (
    "uq_spec",
    "uq_by_topic",
    "topic_keys",
    "responsibilities",
    "focus_topic",
    "topic_labels",
    "topic_parent",
    "topic_tree",
    "pending_proposal",
    "split_undo",
)
CONFIRM_FIELDS: tuple[str, ...] = (
    "uq_spec",
    "uq_by_topic",
    "pending_proposal",
    "split_undo",
)


def _topic_index(keys: Sequence[str], focus: str) -> int:
    key = str(focus)
    if key in keys:
        return list(keys).index(key)
    try:
        idx = int(key.replace("T", ""))
        if 0 <= idx < len(keys):
            return idx
    except ValueError:
        pass
    return 0


def _catalogue_from_fields(
    *,
    responsibilities: Any,
    topic_keys_existing: Any = None,
    topic_labels: Any = None,
    topic_parent: Any = None,
    focus_topic: Any = None,
) -> TopicCatalogue:
    """Unpack stored YAML fields into a ``TopicCatalogue``."""
    R = np.asarray(responsibilities, dtype=float)
    if R.ndim != 2:
        raise ValueError(f"responsibilities must be 2-D, got shape {R.shape}")
    existing = topic_keys_existing
    keys = tuple(
        str(x)
        for x in (
            existing
            if existing is not None
            else topic_keys(R.shape[1])
        )
    )
    if len(keys) != R.shape[1]:
        keys = tuple(topic_keys(R.shape[1]))
    labels = (
        {str(k): str(v) for k, v in topic_labels.items()}
        if isinstance(topic_labels, dict)
        else {key: f"Topic {i}" for i, key in enumerate(keys)}
    )
    parent = _topic_parent_map(topic_parent, keys)
    focus = str(focus_topic) if focus_topic not in (None, "") else keys[0]
    if focus not in keys:
        focus = keys[0]
    return TopicCatalogue(
        keys=keys,
        responsibilities=R,
        labels=labels,
        parent=parent,
        focus=focus,
    )


def _seed_fit_record(
    cat: TopicCatalogue,
    X: np.ndarray,
    phrases: Any,
    sigma2: float,
    *,
    component_fits: Sequence[dict] | None = None,
    mass_threshold: float = 0.05,
) -> dict[str, Any]:
    """Pack catalogue + derived planes/tree into the admitted seed record."""
    phrase_list = _phrase_list(phrases, X.shape[0])
    uq_map = rebuild_uq_by_topic(
        X,
        cat.responsibilities,
        phrases=phrase_list,
        sigma2=float(sigma2),
        component_fits=component_fits,
    )
    focus = cat.focus
    tree = topic_tree_markdown(cat, mass_threshold=float(mass_threshold))
    spec = uq_map.get(focus) or next(iter(uq_map.values()), {})
    return {
        "responsibilities": cat.responsibilities.tolist(),
        "uq_by_topic": uq_map,
        "uq_spec": spec,
        "topic_keys": list(cat.keys),
        "topic_labels": dict(cat.labels),
        "topic_parent": dict(cat.parent),
        "topic_tree": tree,
        "focus_topic": focus,
    }


def subject_grain_seed_fit(
    embeddings: ArrayLike,
    phrases: Iterable[object] | None = None,
    sigma2: float | None = None,
    sigma2_mode: str = "fixed",
    em_accept: int = 40,
    k: int = 1,
    force_refit: bool = False,  # accepted; ignored (CIP-001F memo replaces it)
    responsibilities: object = None,
    uq_by_topic: object = None,
    uq_spec: object = None,
    topic_keys_existing: object = None,
    topic_labels: object = None,
    topic_parent: object = None,
    topic_tree: object = None,
    focus_topic: object = None,
    seed: int = 0,
    row_weights: np.ndarray | None = None,
    **_kwargs: object,
) -> Mapping[str, Any]:
    """k=1 (or k) MPPCA seed on a packed corpus row (CIP-0015 / CIP-0005).

    Returns a name→value mapping for lynguine named multi-output::

        responsibilities, uq_by_topic, uq_spec, topic_keys, topic_labels,
        topic_parent, topic_tree, focus_topic
    """
    del force_refit, responsibilities, uq_by_topic, uq_spec
    del topic_keys_existing, topic_labels, topic_parent, topic_tree, focus_topic
    X = _as_embedding_matrix(embeddings)
    if X.ndim != 2:
        raise ValueError(
            f"subject_grain_seed_fit embeddings must be 2-D, got shape {X.shape}"
        )

    k_i = 1 if k is None else int(k)
    max_iter = 40 if em_accept is None else int(em_accept)
    mode = str(sigma2_mode or "fixed").strip().lower()
    weights = row_weights
    if mode == "profile":
        profiled = profile_topic_sigma2(
            X, k_i, seed=int(seed), max_iter=max_iter, row_weights=weights
        )
        fit = as_fit_dict(profiled["fit"])
        s2 = float(profiled["sigma2"])
        keys = topic_keys(fit["responsibilities"].shape[1])
        cat = TopicCatalogue(
            keys=tuple(keys),
            responsibilities=np.asarray(fit["responsibilities"], float),
            labels={key: f"Topic {i}" for i, key in enumerate(keys)},
            parent={key: None for key in keys},
            focus=keys[0],
        )
        return _seed_fit_record(
            cat, X, phrases, s2, component_fits=fit.get("component_fits")
        )

    s2 = DEFAULT_TOPIC_SIGMA2 if sigma2 is None else float(sigma2)
    cat = grain_seed(
        X,
        k_i,
        sigma2=s2,
        seed=int(seed),
        max_iter=max_iter,
        row_weights=weights,
    )
    # Re-fit component_fits for plane rebuild (grain_seed does not expose them).
    R = cat.responsibilities
    cfs = [fit_weighted_ppca(X, R[:, j], s2, seed=int(seed)) for j in range(R.shape[1])]
    return _seed_fit_record(cat, X, phrases, s2, component_fits=cfs)


def subject_grain_propose_split(
    embeddings: Any,
    responsibilities: Any,
    phrases: Any = None,
    focus_topic: Any = "T0",
    sigma2: float | None = None,
    em_accept: int | None = None,
    mass_threshold: float = 0.05,
    n_children: int = 2,
    topic_labels: Any = None,
    topic_parent: Any = None,
    seed: int = 0,
    cluster_method: Any = "mppca",
    topic_keys_existing: Any = None,
    **_kwargs: object,
) -> Mapping[str, Any]:
    """Propose a soft split via ``grain_propose_split``; pack pending/undo.

    Returns
    -------
    Mapping
        ``uq_spec``, ``uq_by_topic``, ``topic_keys``, ``responsibilities``,
        ``focus_topic``, ``topic_labels``, ``topic_parent``, ``topic_tree``,
        ``pending_proposal``, ``split_undo``.
    """
    require_soft_method(cluster_method)
    X = _as_embedding_matrix(embeddings)
    s2 = DEFAULT_TOPIC_SIGMA2 if sigma2 is None else float(sigma2)
    em_iters = max(1, DEFAULT_EM_ACCEPT if em_accept is None else int(em_accept))
    phrase_list = _phrase_list(phrases, len(X))

    before = _catalogue_from_fields(
        responsibilities=responsibilities,
        topic_keys_existing=topic_keys_existing or _kwargs.get("topic_keys"),
        topic_labels=topic_labels,
        topic_parent=topic_parent,
        focus_topic=focus_topic,
    )
    focus_idx = _topic_index(before.keys, before.focus)
    parent_key = before.keys[focus_idx]

    # Undo snapshot: catalogue fields only (no EM controls).
    cfs = [
        fit_weighted_ppca(X, before.responsibilities[:, j], s2)
        for j in range(before.responsibilities.shape[1])
    ]
    uq_before = rebuild_uq_by_topic(
        X,
        before.responsibilities,
        phrases=phrase_list,
        sigma2=s2,
        component_fits=cfs,
    )
    focus_before = (
        parent_key if parent_key in uq_before else next(iter(uq_before), parent_key)
    )
    split_undo = {
        "topic_keys": list(before.keys),
        "responsibilities": before.responsibilities.tolist(),
        "focus_topic": focus_before,
        "topic_labels": dict(before.labels),
        "topic_parent": dict(before.parent),
        "uq_spec": uq_before.get(focus_before),
        "uq_by_topic": uq_before,
    }

    proposal = grain_propose_split(
        before,
        X,
        sigma2=s2,
        seed=int(seed),
        max_iter=em_iters,
        mass_threshold=float(mass_threshold),
        n_children=int(n_children),
        focus=parent_key,
    )
    after = proposal.after
    # Display labels: keep named parent for placeholders (adapter concern).
    parent_label = before.labels.get(parent_key, parent_key)
    parent_display = _short_parent_for_placeholder(parent_label, parent_key)
    labels_out = dict(after.labels)
    for t, ck in enumerate(proposal.child_keys):
        labels_out[ck] = f"«{parent_display}» → (unnamed {t})"
    parent_out = dict(after.parent)
    if _is_provisional_label(parent_label, parent_key):
        for ck in proposal.child_keys:
            parent_out[str(ck)] = None
    else:
        # Prefer display label for virtual tree header when parent is named.
        for ck in proposal.child_keys:
            parent_out[str(ck)] = parent_label
        parent_out = _prune_ghost_parents(parent_out, labels_out)

    after = TopicCatalogue(
        keys=after.keys,
        responsibilities=after.responsibilities,
        labels=labels_out,
        parent=parent_out,
        focus=proposal.child_keys[0],
    )

    # Planes + pending overlay (Layer 4 display packing stays in the adapter).
    R_new = after.responsibilities
    planes_after_accept = rebuild_uq_by_topic(
        X,
        R_new,
        phrases=phrase_list,
        sigma2=s2,
    )
    # Rebuild local child fits for overlay when possible.
    child_cfs = [
        fit_weighted_ppca(X, R_new[:, after.keys.index(ck)], s2)
        for ck in proposal.child_keys
        if ck in after.keys
    ]
    parent_cf = cfs[focus_idx] if 0 <= focus_idx < len(cfs) else None
    focus_new = after.focus
    proposed = None
    if parent_cf is not None and child_cfs:
        from ..topic_figures import proposed_split_plotly_spec

        # Soft parent mass from before.
        parent_mass = before.responsibilities[:, focus_idx]
        proposed = proposed_split_plotly_spec(
            X,
            parent_mass=parent_mass,
            parent_component_fit=parent_cf,
            child_component_fits=child_cfs,
            responsibilities=R_new,
            phrases=phrase_list,
            child_labels=[labels_out[ck] for ck in proposal.child_keys],
            parent_label=parent_display,
            sigma2=s2,
        )
    if proposed is None:
        proposed = planes_after_accept.get(focus_new) or next(
            iter(planes_after_accept.values()), {}
        )
    uq_by_topic_out: MutableMapping[str, Any] = dict(planes_after_accept)
    for ck in proposal.child_keys:
        uq_by_topic_out[ck] = proposed

    pending_proposal = {
        "kind": "split",
        "accepted": False,
        "parent": parent_key,
        "parent_label": parent_display,
        "children": list(proposal.child_keys),
        "k_before": len(before.keys),
        "k_after": len(after.keys),
        "focus": focus_new,
        "planes_after_accept": planes_after_accept,
        "history_entry": {
            "action": "split",
            "parent": parent_key,
            "parent_label": parent_display,
            "children": list(proposal.child_keys),
            "k_before": len(before.keys),
            "k_after": len(after.keys),
            "n_children": int(n_children),
        },
    }
    tree = topic_tree_markdown(after, mass_threshold=float(mass_threshold))
    return {
        "uq_spec": proposed,
        "uq_by_topic": dict(uq_by_topic_out),
        "topic_keys": list(after.keys),
        "responsibilities": R_new.tolist(),
        "focus_topic": focus_new,
        "topic_labels": labels_out,
        "topic_parent": parent_out,
        "topic_tree": tree,
        "pending_proposal": pending_proposal,
        "split_undo": split_undo,
    }


def subject_grain_confirm_split(
    pending_proposal: Any = None,
) -> Mapping[str, Any]:
    """Seal a proposed split: overlay → per-topic planes; clear pending/undo.

    Does not touch EM controls.

    Returns
    -------
    Mapping
        ``uq_spec``, ``uq_by_topic``, ``pending_proposal``, ``split_undo``.
    """
    empty = {
        "uq_spec": None,
        "uq_by_topic": None,
        "pending_proposal": None,
        "split_undo": None,
    }
    if not isinstance(pending_proposal, dict) or not pending_proposal:
        return empty
    planes = pending_proposal.get("planes_after_accept")
    focus = pending_proposal.get("focus")
    if not isinstance(planes, dict) or not planes:
        return empty
    uq_spec = planes.get(focus) if focus is not None else None
    if uq_spec is None:
        uq_spec = next(iter(planes.values()), {})
    return {
        "uq_spec": uq_spec,
        "uq_by_topic": planes,
        "pending_proposal": None,
        "split_undo": None,
    }


def subject_grain_undo_split(
    split_undo: Any = None,
    embeddings: Any = None,
    phrases: Any = None,
    sigma2: Any = None,
) -> Mapping[str, Any]:
    """Reject a proposed split: restore catalogue geometry; clear pending/undo.

    Returns
    -------
    Mapping
        Same keys as propose (``pending_proposal`` / ``split_undo`` cleared).
    """
    if not isinstance(split_undo, dict) or not split_undo:
        raise ValueError("No split_undo snapshot — nothing to reject.")
    cat = _catalogue_from_fields(
        responsibilities=split_undo.get("responsibilities"),
        topic_keys_existing=split_undo.get("topic_keys"),
        topic_labels=split_undo.get("topic_labels"),
        topic_parent=split_undo.get("topic_parent"),
        focus_topic=split_undo.get("focus_topic"),
    )
    uq_by_topic = split_undo.get("uq_by_topic") or {}
    uq_spec = split_undo.get("uq_spec")
    if embeddings is not None and sigma2 is not None:
        try:
            X = _as_embedding_matrix(embeddings)
            s2 = float(sigma2)
            if X.ndim == 2 and cat.responsibilities.shape[0] == len(X):
                uq_by_topic = dict(
                    topic_local_planes(cat, X, sigma2=s2, phrases=_phrase_list(phrases, len(X)))
                )
                uq_spec = uq_by_topic.get(cat.focus) or next(
                    iter(uq_by_topic.values()), {}
                )
        except (TypeError, ValueError):
            pass
    if uq_spec is None and isinstance(uq_by_topic, dict) and uq_by_topic:
        uq_spec = uq_by_topic.get(cat.focus) or next(iter(uq_by_topic.values()), {})
    tree = topic_tree_markdown(cat)
    return {
        "uq_spec": uq_spec,
        "uq_by_topic": uq_by_topic,
        "topic_keys": list(cat.keys),
        "responsibilities": cat.responsibilities.tolist(),
        "focus_topic": cat.focus,
        "topic_labels": dict(cat.labels),
        "topic_parent": dict(cat.parent),
        "topic_tree": tree,
        "pending_proposal": None,
        "split_undo": None,
    }
