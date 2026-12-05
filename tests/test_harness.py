"""Restricted harness (CIP-0001 Phase 2d)."""

from __future__ import annotations

import pytest

from vongole.assess.compute import PROFILE_RESTRICTED, Compute
from vongole.harness import (
    assert_rejects_unknown,
    available_names,
    make_restricted_compute,
    recorded_responses,
    run_restricted,
)
from vongole.registry import clear_registry


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registry()
    import vongole.seeds as seeds_mod

    seeds_mod._SEEDS_LOADED = False
    recorded_responses().responses.clear()
    yield
    clear_registry()
    seeds_mod._SEEDS_LOADED = False
    recorded_responses().responses.clear()


def test_restricted_compute_exposes_access_and_seeds():
    compute = make_restricted_compute()
    assert compute.compute_profile == PROFILE_RESTRICTED
    names = available_names(compute)
    assert "today" in names  # lynguine access
    assert "word_count" in names  # vongole seed
    assert "render_liquid" in names


def test_restricted_rejects_unknown_name():
    compute = make_restricted_compute()
    with pytest.raises(ValueError, match="compute_profile='restricted'"):
        compute.gcf_("definitely_not_a_real_compute_fn", data=None)


def test_assert_rejects_unknown_helper():
    assert_rejects_unknown()


def test_run_restricted_pure_seed():
    result = run_restricted("word_count", text="one two three")
    assert result.output == 3
    assert result.evidence_level == "L1"
    assert result.profile == PROFILE_RESTRICTED


def test_run_restricted_unknown_fails():
    with pytest.raises(ValueError, match="not admitted"):
        run_restricted("not_a_seed")


def test_interface_profile_selection():
    compute = Compute({"compute_profile": "restricted"})
    assert compute.compute_profile == PROFILE_RESTRICTED


def test_gca_preserves_lynguine_signature():
    import inspect

    import lynguine.assess.compute as lynguine_compute

    parent = list(inspect.signature(lynguine_compute.Compute.gca_).parameters)
    child = list(inspect.signature(Compute.gca_).parameters)
    assert child == parent


def test_recorded_response_store_stub():
    store = recorded_responses()
    store.record("llm_complete", {"text": "canned"})
    assert store.replay("llm_complete") == {"text": "canned"}
    with pytest.raises(KeyError, match="No recorded response"):
        store.replay("missing")


def test_no_referia_import_in_harness_modules():
    import vongole.harness as harness
    import vongole.assess.compute as compute_mod
    import vongole.registry as registry_mod

    for mod in (harness, compute_mod, registry_mod):
        assert "referia" not in mod.__name__
        source = open(mod.__file__, encoding="utf-8").read()
        assert "import referia" not in source
        assert "from referia" not in source
