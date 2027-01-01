"""Catalogue transitions over the MPPCA core (CIP-0005 Phase 2).

Pure functions of typed catalogues / arrays — no YAML coercion, no figure
overlay packing. Adapters in ``mppca.subjects`` (next backlog task) wrap
these for the admitted tuple surface.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np

from ..mppca.em import mppca_fit
from ..mppca.ppca import DEFAULT_TOPIC_SIGMA2, fit_weighted_ppca
from ..mppca.split import propose_split
from ..mppca.types import as_fit_dict
from .helpers import as_embedding_matrix, topic_keys
from .types import SplitProposal, TopicCatalogue


def _default_labels(keys: Sequence[str]) -> dict[str, str]:
    return {str(k): f"Topic {i}" for i, k in enumerate(keys)}


def _default_parent(keys: Sequence[str]) -> dict[str, str | None]:
    return {str(k): None for k in keys}


def grain_seed(
    X: np.ndarray,
    k: int,
    *,
    sigma2: float = DEFAULT_TOPIC_SIGMA2,
    seed: int = 0,
    max_iter: int = 40,
    row_weights: np.ndarray | None = None,
) -> TopicCatalogue:
    """Fit an initial soft catalogue on embeddings."""
    X = as_embedding_matrix(X)
    fit = as_fit_dict(
        mppca_fit(
            X,
            int(k),
            sigma2=float(sigma2),
            seed=int(seed),
            max_iter=int(max_iter),
            row_weights=row_weights,
        )
    )
    R = np.asarray(fit["responsibilities"], dtype=float)
    keys = tuple(topic_keys(R.shape[1]))
    return TopicCatalogue(
        keys=keys,
        responsibilities=R,
        labels=_default_labels(keys),
        parent=_default_parent(keys),
        focus=keys[0],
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


def _remap_parent_keys(
    old_parent: Mapping[str, str | None],
    keys_old: Sequence[str],
    keys_new: Sequence[str],
    focus_idx: int,
    child_keys: Sequence[str],
    parent_key: str,
) -> dict[str, str | None]:
    """Shift genealogy after replacing ``parent_key`` with ``child_keys``."""
    n_ch = len(child_keys)
    old_to_new: dict[str, str] = {}
    for old_i, old_key in enumerate(keys_old):
        if old_i == focus_idx:
            continue
        if old_i < focus_idx:
            old_to_new[str(old_key)] = str(keys_new[old_i])
        else:
            old_to_new[str(old_key)] = str(keys_new[old_i + n_ch - 1])

    new_map: dict[str, str | None] = {}
    for old_key, new_key in old_to_new.items():
        p = old_parent.get(str(old_key))
        if p in (None, ""):
            new_map[new_key] = None
        elif str(p) == str(parent_key):
            # Live parent removed by the split.
            new_map[new_key] = None
        elif str(p) in old_to_new:
            new_map[new_key] = old_to_new[str(p)]
        else:
            new_map[new_key] = str(p)
    for ck in child_keys:
        new_map[str(ck)] = str(parent_key)
    return new_map


def _remap_labels(
    old_labels: Mapping[str, str],
    keys_old: Sequence[str],
    keys_new: Sequence[str],
    focus_idx: int,
    child_keys: Sequence[str],
    parent_key: str,
) -> dict[str, str]:
    n_ch = len(child_keys)
    labels_out: dict[str, str] = {}
    parent_label = old_labels.get(str(parent_key), str(parent_key))
    for old_i, old_key in enumerate(keys_old):
        if old_i == focus_idx:
            continue
        if old_i < focus_idx:
            new_key = keys_new[old_i]
        else:
            new_key = keys_new[old_i + n_ch - 1]
        labels_out[str(new_key)] = old_labels.get(
            str(old_key), f"Topic {old_i}"
        )
    for t, ck in enumerate(child_keys):
        labels_out[str(ck)] = f"«{parent_label}» → (unnamed {t})"
    return labels_out


def grain_propose_split(
    cat: TopicCatalogue,
    X: np.ndarray,
    *,
    sigma2: float = DEFAULT_TOPIC_SIGMA2,
    seed: int = 0,
    max_iter: int = 40,
    mass_threshold: float = 0.05,
    n_children: int = 2,
    focus: str | None = None,
) -> SplitProposal:
    """Propose a soft split of ``focus`` (default: ``cat.focus``)."""
    X = as_embedding_matrix(X)
    R = np.asarray(cat.responsibilities, dtype=float)
    if R.shape[0] != X.shape[0]:
        raise ValueError(
            f"catalogue rows {R.shape[0]} != embeddings rows {X.shape[0]}"
        )
    s2 = float(sigma2)
    focus_key = str(focus) if focus is not None else str(cat.focus)
    focus_idx = _topic_index(cat.keys, focus_key)
    parent_key = str(cat.keys[focus_idx])

    cfs = [fit_weighted_ppca(X, R[:, j], s2) for j in range(R.shape[1])]
    out = propose_split(
        X,
        {"responsibilities": R, "sigma2": s2, "component_fits": cfs},
        focus_idx,
        n_children=int(n_children),
        seed=int(seed),
        mass_threshold=float(mass_threshold),
        max_iter=int(max_iter),
    )
    new_fit = out["fit"]
    R_new = np.asarray(new_fit["responsibilities"], dtype=float)
    keys_new = tuple(topic_keys(R_new.shape[1]))
    child_keys = tuple(str(keys_new[int(c)]) for c in out["dirty"])
    labels_out = _remap_labels(
        cat.labels, cat.keys, keys_new, focus_idx, child_keys, parent_key
    )
    parent_out = _remap_parent_keys(
        cat.parent, cat.keys, keys_new, focus_idx, child_keys, parent_key
    )
    after = TopicCatalogue(
        keys=keys_new,
        responsibilities=R_new,
        labels=labels_out,
        parent=parent_out,
        focus=child_keys[0],
    )
    return SplitProposal(
        before=cat,
        after=after,
        parent_key=parent_key,
        child_keys=child_keys,
    )


def grain_confirm(proposal: SplitProposal) -> TopicCatalogue:
    """Accept a proposal → the after catalogue."""
    return proposal.after


def grain_undo(proposal: SplitProposal) -> TopicCatalogue:
    """Reject a proposal → the before catalogue."""
    return proposal.before


def grain_relabel(
    cat: TopicCatalogue,
    key: str,
    label: str,
) -> TopicCatalogue:
    """Return a catalogue with ``key``'s display label replaced."""
    key = str(key)
    if key not in cat.keys:
        raise ValueError(f"key {key!r} not in catalogue keys {cat.keys}")
    labels = dict(cat.labels)
    labels[key] = str(label)
    return TopicCatalogue(
        keys=cat.keys,
        responsibilities=cat.responsibilities,
        labels=labels,
        parent=cat.parent,
        focus=cat.focus,
    )
