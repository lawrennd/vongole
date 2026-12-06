"""CIP-0005 Phase 2: catalogue transition properties."""

from __future__ import annotations

import numpy as np
import pytest

from vongole.functions.grain.transitions import (
    SplitProposal,
    TopicCatalogue,
    grain_confirm,
    grain_propose_split,
    grain_relabel,
    grain_seed,
    grain_undo,
    topic_local_planes,
    topic_tree_markdown,
)


def _embeddings(n: int = 40, d: int = 8, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, d))
    return X / np.linalg.norm(X, axis=1, keepdims=True)


def test_grain_seed_shapes_and_roots():
    X = _embeddings()
    cat = grain_seed(X, k=3, sigma2=0.02, seed=1, max_iter=15)
    assert isinstance(cat, TopicCatalogue)
    assert cat.keys == ("T0", "T1", "T2")
    assert cat.responsibilities.shape == (X.shape[0], 3)
    assert np.allclose(cat.responsibilities.sum(axis=1), 1.0, atol=1e-10)
    assert cat.focus == "T0"
    assert all(cat.parent[k] is None for k in cat.keys)


def test_undo_confirm_identities():
    X = _embeddings(seed=2)
    before = grain_seed(X, k=2, sigma2=0.02, seed=2, max_iter=20)
    proposal = grain_propose_split(
        before, X, sigma2=0.02, seed=3, max_iter=12, n_children=2
    )
    assert isinstance(proposal, SplitProposal)
    assert grain_undo(proposal) == proposal.before
    assert grain_confirm(proposal) == proposal.after
    assert grain_undo(proposal) == before


def test_split_genealogy_and_key_growth():
    X = _embeddings(seed=4)
    before = grain_seed(X, k=2, sigma2=0.02, seed=4, max_iter=20)
    parent_key = before.focus
    proposal = grain_propose_split(
        before,
        X,
        sigma2=0.02,
        seed=5,
        max_iter=12,
        n_children=2,
        focus=parent_key,
    )
    after = proposal.after
    assert proposal.parent_key == parent_key
    assert len(proposal.child_keys) == 2
    assert len(after.keys) == len(before.keys) + len(proposal.child_keys) - 1
    # topic_keys(k) always renumbers T0..Tk-1, so a split of T0 reuses "T0"
    # as a child id; genealogy still records parent[c] == parent_key.
    for ck in proposal.child_keys:
        assert after.parent[ck] == proposal.parent_key
        assert ck in after.keys


def test_topic_tree_markdown_mentions_each_key_once():
    X = _embeddings(seed=6)
    cat = grain_seed(X, k=3, sigma2=0.02, seed=6, max_iter=10)
    md = topic_tree_markdown(cat)
    for key in cat.keys:
        assert md.count(f'title="{key}"') == 1, (key, md)

    # After split: every *live* key still appears once.
    proposal = grain_propose_split(
        cat, X, sigma2=0.02, seed=7, max_iter=10, n_children=2
    )
    md2 = topic_tree_markdown(proposal.after)
    for key in proposal.after.keys:
        assert md2.count(f'title="{key}"') == 1, (key, md2)


def test_grain_relabel_preserves_geometry():
    X = _embeddings(seed=8)
    cat = grain_seed(X, k=2, sigma2=0.02, seed=8, max_iter=10)
    rel = grain_relabel(cat, "T1", "Renamed topic")
    assert rel.labels["T1"] == "Renamed topic"
    assert rel.labels["T0"] == cat.labels["T0"]
    assert np.array_equal(rel.responsibilities, cat.responsibilities)
    assert rel.keys == cat.keys
    assert rel.parent == cat.parent
    assert rel.focus == cat.focus


def test_topic_local_planes_keys():
    X = _embeddings(n=24, d=6, seed=9)
    cat = grain_seed(X, k=2, sigma2=0.02, seed=9, max_iter=8)
    planes = topic_local_planes(cat, X, sigma2=0.02)
    assert set(planes.keys()) == set(cat.keys)
    assert cat.focus in planes


def test_module_soft_line_guard():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "vongole/functions/grain/transitions"
    for path in root.glob("*.py"):
        n = sum(1 for _ in path.open())
        assert n <= 400, f"{path.name} has {n} lines (soft ~400 guard)"
