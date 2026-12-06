"""CIP-0005 Phase 2: subject adapters + admission boundary."""

from __future__ import annotations

import numpy as np
import pytest

from vongole.functions.grain.mppca.subjects import (
    _catalogue_from_fields,
    _seed_fit_fields,
    subject_grain_propose_split,
    subject_grain_seed_fit,
)
from vongole.functions.grain.transitions import TopicCatalogue, grain_seed
from vongole.harness import run_restricted
from vongole.registry import clear_registry, get_registry
from vongole.seeds import (
    _DROPPED_WAVE_E_UX,
    WAVE_E_GRAIN_SEEDS,
    load_seeds,
)


@pytest.fixture(autouse=True)
def _clean_registry(monkeypatch):
    import vongole.seeds as seeds_mod

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    seeds_mod._SEEDS_LOADED = False
    clear_registry()
    yield
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


def _emb(n=12, d=4, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, d))
    return (X / np.linalg.norm(X, axis=1, keepdims=True)).tolist()


def test_propose_admitted_and_naming_still_dropped():
    load_seeds()
    names = set(get_registry())
    assert "subject_grain_propose_split" in names
    assert "subject_grain_propose_split" in WAVE_E_GRAIN_SEEDS
    assert "subject_grain_propose_split" not in _DROPPED_WAVE_E_UX
    assert "subject_grain_name_focus_topic" in _DROPPED_WAVE_E_UX
    assert "subject_grain_ensure_seed_names" in _DROPPED_WAVE_E_UX
    assert get_registry()["subject_grain_propose_split"].spec.effect == "state-passing"
    assert get_registry()["subject_grain_seed_fit"].spec.effect == "state-passing"
    assert get_registry()["subject_grain_seed_fit"].highest_evidence_level() == "L2"
    assert get_registry()["subject_grain_propose_split"].highest_evidence_level() == "L2"
    assert get_registry()["subject_grain_fit"].highest_evidence_level() == "L2"
    assert get_registry()["subject_grain_confirm_split"].highest_evidence_level() == "L1"


def test_propose_restricted_harness():
    load_seeds()
    emb = _emb()
    seed_out = run_restricted(
        "subject_grain_seed_fit",
        embeddings=emb,
        phrases=[f"p{i}" for i in range(len(emb))],
        k=2,
        force_refit=True,
        seed=0,
    ).output
    R = seed_out[0]
    out = run_restricted(
        "subject_grain_propose_split",
        embeddings=emb,
        responsibilities=R,
        focus_topic="T0",
        sigma2=0.05,
        seed=1,
        n_children=2,
    ).output
    assert isinstance(out, tuple) and len(out) == 10
    assert isinstance(out[8], dict) and out[8].get("kind") == "split"
    assert isinstance(out[9], dict) and "responsibilities" in out[9]


def test_adapter_round_trip_seed_fields():
    X = np.asarray(_emb(seed=3), dtype=float)
    cat = grain_seed(X, k=2, sigma2=0.02, seed=3, max_iter=10)
    packed = _seed_fit_fields(cat, X, [f"p{i}" for i in range(len(X))], 0.02)
    R, _uq, _spec, keys, labels, parent, _tree, focus = packed
    again = _catalogue_from_fields(
        responsibilities=R,
        topic_keys_existing=keys,
        topic_labels=labels,
        topic_parent=parent,
        focus_topic=focus,
    )
    assert again.keys == cat.keys
    assert again.focus == cat.focus
    assert np.allclose(again.responsibilities, cat.responsibilities)
    assert dict(again.labels) == dict(cat.labels)
    assert dict(again.parent) == dict(cat.parent)


def test_seed_adapter_tuple_shape():
    emb = _emb(seed=4)
    out = subject_grain_seed_fit(
        emb, phrases=[f"p{i}" for i in range(len(emb))], k=2, force_refit=True, seed=4
    )
    assert isinstance(out, tuple) and len(out) == 8
    assert np.asarray(out[0]).shape[1] == 2
