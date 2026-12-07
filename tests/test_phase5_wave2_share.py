"""CIP-0002 Wave 2 share-compare admissions."""

from __future__ import annotations

import pytest

from vongole.harness import available_names, make_restricted_compute, run_restricted
from vongole.registry import clear_registry, get_registry
from vongole.seeds import WAVE2_SHARE_SEEDS, deferred_seed_names, load_seeds


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registry()
    import vongole.seeds as seeds_mod

    seeds_mod._SEEDS_LOADED = False
    yield
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


def test_wave2_share_admitted():
    load_seeds()
    assert WAVE2_SHARE_SEEDS <= set(get_registry())
    for name in WAVE2_SHARE_SEEDS:
        assert get_registry()[name].highest_evidence_level() == "L1"
        assert name not in deferred_seed_names()


def test_wave2_share_restricted_names():
    names = available_names(make_restricted_compute())
    for name in WAVE2_SHARE_SEEDS:
        assert name in names


def test_run_format_share_compare_smoke():
    result = run_restricted(
        "run_format_share_compare",
        doc_ids=["d1", "d1", "d2", "d2"],
        responsibilities=[
            [1.0, 0.0],
            [0.8, 0.2],
            [0.1, 0.9],
            [0.0, 1.0],
        ],
        groups=["workshop", "workshop", "chatbot", "chatbot"],
        kinds=["concern", "benefit", "concern", "condition"],
        n_boot=50,
        seed=0,
        min_mass=0.0,
    )
    assert isinstance(result.output, tuple)
    assert len(result.output) == 7


def test_run_basis_share_compare_smoke():
    result = run_restricted(
        "run_basis_share_compare",
        bases=["personal_experience", "principle", "others_experience", "principle"],
        formats=["workshop", "workshop", "chatbot", "chatbot"],
        doc_ids=["d1", "d1", "d2", "d2"],
        n_boot=50,
        seed=0,
    )
    basis_mix, experience_gap, basis_md, gap_md, n_docs = result.output
    assert isinstance(basis_mix, list)
    assert isinstance(basis_md, str)
    assert isinstance(gap_md, str)


def test_run_basis_share_compare_missing_bases_ok():
    """CIP-0011 precompute may call with no bases kwargs (empty smoke pack)."""
    result = run_restricted("run_basis_share_compare", n_boot=10, seed=0)
    basis_mix, experience_gap, basis_md, gap_md, n_docs = result.output
    assert basis_mix == []
    assert experience_gap == []
    assert "No coded grounds" in basis_md
    assert n_docs == {}
