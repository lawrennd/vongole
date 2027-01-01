"""CIP-0005 Phase 2–4: subject adapters + admission boundary."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pytest

from vongole.functions.grain.mppca.subjects import (
    SEED_FIT_FIELDS,
    _catalogue_from_fields,
    _seed_fit_record,
    subject_grain_seed_fit,
)
from vongole.functions.grain.transitions import grain_seed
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


def test_propose_admitted_and_seed_naming_still_dropped():
    load_seeds()
    names = set(get_registry())
    assert "subject_grain_propose_split" in names
    assert "subject_grain_propose_split" in WAVE_E_GRAIN_SEEDS
    assert "subject_grain_propose_split" not in _DROPPED_WAVE_E_UX
    # CIP-0010 admitted naming on request.
    assert "subject_grain_name_focus_topic" not in _DROPPED_WAVE_E_UX
    assert "subject_grain_ensure_seed_names" in _DROPPED_WAVE_E_UX
    assert get_registry()["subject_grain_propose_split"].spec.effect == "state-passing"
    assert get_registry()["subject_grain_seed_fit"].spec.effect == "state-passing"
    assert get_registry()["subject_grain_seed_fit"].highest_evidence_level() == "L2"
    assert (
        get_registry()["subject_grain_propose_split"].highest_evidence_level() == "L2"
    )
    assert get_registry()["subject_grain_fit"].highest_evidence_level() == "L2"
    assert (
        get_registry()["subject_grain_confirm_split"].highest_evidence_level() == "L1"
    )
    seed_spec = get_registry()["subject_grain_seed_fit"].spec
    assert isinstance(seed_spec.outputs, Mapping)
    assert set(seed_spec.outputs) == set(SEED_FIT_FIELDS)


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
    R = seed_out["responsibilities"]
    out = run_restricted(
        "subject_grain_propose_split",
        embeddings=emb,
        responsibilities=R,
        focus_topic="T0",
        sigma2=0.05,
        seed=1,
        n_children=2,
    ).output
    assert isinstance(out, Mapping) and len(out) == 10
    assert (
        isinstance(out["pending_proposal"], dict)
        and out["pending_proposal"].get("kind") == "split"
    )
    assert (
        isinstance(out["split_undo"], dict) and "responsibilities" in out["split_undo"]
    )


def test_adapter_round_trip_seed_fields():
    X = np.asarray(_emb(seed=3), dtype=float)
    cat = grain_seed(X, k=2, sigma2=0.02, seed=3, max_iter=10)
    packed = _seed_fit_record(cat, X, [f"p{i}" for i in range(len(X))], 0.02)
    again = _catalogue_from_fields(
        responsibilities=packed["responsibilities"],
        topic_keys_existing=packed["topic_keys"],
        topic_labels=packed["topic_labels"],
        topic_parent=packed["topic_parent"],
        focus_topic=packed["focus_topic"],
    )
    assert again.keys == cat.keys
    assert again.focus == cat.focus
    assert np.allclose(again.responsibilities, cat.responsibilities)
    assert dict(again.labels) == dict(cat.labels)
    assert dict(again.parent) == dict(cat.parent)


def test_seed_adapter_record_shape():
    emb = _emb(seed=4)
    out = subject_grain_seed_fit(
        emb, phrases=[f"p{i}" for i in range(len(emb))], k=2, force_refit=True, seed=4
    )
    assert isinstance(out, Mapping) and set(out) >= set(SEED_FIT_FIELDS)
    assert np.asarray(out["responsibilities"]).shape[1] == 2
