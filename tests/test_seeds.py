"""First pure seed batch (CIP-0001 Phase 2c)."""

from __future__ import annotations

import pytest

from vongole.registry import clear_registry, get_registry
from vongole.seeds import (
    DEFERRED_SEEDS,
    OUT_OF_SCOPE_SEEDS,
    deferred_seed_names,
    load_seeds,
)


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registry()
    # Reset load flag by clearing and calling load_seeds fresh.
    import vongole.seeds as seeds_mod

    seeds_mod._SEEDS_LOADED = False
    yield
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


EXPECTED_SEEDS = {
    "add",
    "subtract",
    "multiply",
    "gte",
    "lte",
    "matmul",
    "dot",
    "max",
    "len",
    "sum",
    "next_integer",
    "word_count",
    "paragraph_split",
    "return_longest",
    "return_shortest",
    "list_lengths",
}


def test_load_seeds_admits_first_batch():
    load_seeds()
    names = set(get_registry())
    assert EXPECTED_SEEDS <= names
    for name in EXPECTED_SEEDS:
        entry = get_registry()[name]
        assert entry.highest_evidence_level() == "L1"
        assert entry.spec.effect == "pure"


def test_deferred_inventory_empty_after_cip0003_close():
    deferred = deferred_seed_names()
    assert deferred == {}
    assert deferred == DEFERRED_SEEDS
    assert "ascending" in OUT_OF_SCOPE_SEEDS
    assert "map" in OUT_OF_SCOPE_SEEDS
    assert "subject_grain_fit" not in OUT_OF_SCOPE_SEEDS
    assert "llm_complete" not in OUT_OF_SCOPE_SEEDS


def test_seed_word_count_behaviour():
    load_seeds()
    fn = get_registry()["word_count"].primary().callable
    assert fn("hello world") == 2
    assert fn("") == 0


def test_seed_add_behaviour():
    load_seeds()
    fn = get_registry()["add"].primary().callable
    assert fn(2, 3) == 5
