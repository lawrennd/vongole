"""CIP-0005 Phases 3–4: named records, Spec.outputs maps, resolve_arg_types."""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from vongole.assess.compute import Compute
from vongole.functions.grain.mppca.subjects import (
    CONFIRM_FIELDS,
    PROPOSE_UNDO_FIELDS,
    SEED_FIT_FIELDS,
)
from vongole.functions.grain.vq import VQ_FIT_FIELDS
from vongole.harness import run_restricted
from vongole.registry import clear_registry, get_registry
from vongole.seeds import load_seeds


@pytest.fixture(autouse=True)
def _clean_registry(monkeypatch):
    import vongole.seeds as seeds_mod

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    seeds_mod._SEEDS_LOADED = False
    clear_registry()
    yield
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


def test_grain_specs_declare_typed_output_maps():
    load_seeds()
    reg = get_registry()
    assert set(reg["subject_grain_seed_fit"].spec.outputs) == set(SEED_FIT_FIELDS)
    assert set(reg["subject_grain_propose_split"].spec.outputs) == set(
        PROPOSE_UNDO_FIELDS
    )
    assert set(reg["subject_grain_confirm_split"].spec.outputs) == set(CONFIRM_FIELDS)
    assert set(reg["subject_vq_fit"].spec.outputs) == set(VQ_FIT_FIELDS)
    assert isinstance(reg["subject_grain_seed_fit"].spec.outputs, Mapping)


def test_resolve_arg_types_from_spec_inputs():
    load_seeds()
    engine = Compute({}, compute_profile="restricted")
    types = engine.resolve_arg_types("subject_grain_seed_fit")
    assert types is not None
    assert types["k"] == "int"
    assert types["force_refit"] == "bool"
    assert engine.resolve_arg_types("__not_admitted__") is None


def test_confirm_and_undo_return_records():
    load_seeds()
    emb = [[1.0, 0.0], [0.0, 1.0], [0.5, 0.5], [0.4, 0.6]]
    seed = run_restricted(
        "subject_grain_seed_fit",
        embeddings=emb,
        phrases=["a", "b", "c", "d"],
        k=1,
        seed=0,
    ).output
    propose = run_restricted(
        "subject_grain_propose_split",
        embeddings=emb,
        responsibilities=seed["responsibilities"],
        focus_topic=seed["focus_topic"],
        sigma2=0.05,
        seed=1,
        n_children=2,
    ).output
    confirm = run_restricted(
        "subject_grain_confirm_split",
        pending_proposal=propose["pending_proposal"],
    ).output
    assert set(confirm) == set(CONFIRM_FIELDS)
    assert confirm["pending_proposal"] is None
    undo = run_restricted(
        "subject_grain_undo_split",
        split_undo=propose["split_undo"],
    ).output
    assert set(undo) == set(PROPOSE_UNDO_FIELDS)
    assert undo["split_undo"] is None
    assert undo["pending_proposal"] is None
