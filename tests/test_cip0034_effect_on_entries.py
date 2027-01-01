"""Compute registry entries carry the spec's effect class (lynguine CIP-0034) and version."""

from __future__ import annotations

import pytest

from vongole.candidates import candidate, candidate_compute_entries, clear_candidates
from vongole.registry import (
    EFFECT_CLASSES,
    Spec,
    admitted_compute_entries,
    clear_registry,
    get_registry,
)
from vongole.seeds import load_seeds


@pytest.fixture(autouse=True)
def _clean_state():
    import vongole.seeds as seeds_mod

    clear_candidates()
    clear_registry()
    seeds_mod._SEEDS_LOADED = False
    yield
    clear_candidates()
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


def test_every_admitted_entry_emits_its_spec_effect():
    load_seeds()
    registry = get_registry()
    entries = admitted_compute_entries(minimum_level="L0")
    assert entries
    for entry in entries:
        assert entry["effect"] in EFFECT_CLASSES
        assert entry["effect"] == registry[entry["name"]].spec.effect


@pytest.mark.parametrize(
    "name",
    ["llm_extract_phrases", "llm_embed", "llm_embed_extraction_phrases"],
)
def test_llm_seeds_declare_external(name):
    load_seeds()
    effects = {
        e["name"]: e["effect"] for e in admitted_compute_entries(minimum_level="L0")
    }
    assert effects[name] == "external"


def test_existing_entry_keys_are_unchanged():
    load_seeds()
    for entry in admitted_compute_entries(minimum_level="L0"):
        assert set(entry) == {
            "name",
            "function",
            "context",
            "default_args",
            "effect",
            "version",
            "docstr",
        }
        assert entry["context"] is False
        assert entry["default_args"] == {}
        assert entry["docstr"].startswith(f"vongole-admitted ({entry['effect']}); ")


def test_every_admitted_entry_emits_its_spec_version():
    load_seeds()
    registry = get_registry()
    versions = {
        e["name"]: e["version"] for e in admitted_compute_entries(minimum_level="L0")
    }
    assert versions == {name: registry[name].spec.version for name in versions}
    # A bumped spec whose implementation version was left at its default.
    component = registry["llm_extract_phrases"]
    assert component.spec.version != component.primary().version
    assert versions["llm_extract_phrases"] == component.spec.version


def test_candidate_entries_emit_version():
    spec = Spec(inputs={"x": "int"}, outputs={"y": "int"}, effect="pure", version="7")

    @candidate("trial_version", spec, note="version test")
    def trial_version(x: int) -> dict[str, int]:
        return {"y": x}

    (entry,) = candidate_compute_entries()
    assert entry["version"] == "7"


@pytest.mark.parametrize("effect", sorted(EFFECT_CLASSES))
def test_candidate_entries_emit_effect(effect):
    spec = Spec(inputs={"x": "int"}, outputs={"y": "int"}, effect=effect)

    @candidate("trial_effect", spec, note="CIP-0034 effect test")
    def trial_effect(x: int) -> dict[str, int]:
        return {"y": x}

    (entry,) = candidate_compute_entries()
    assert entry["effect"] == effect
    assert entry["docstr"].startswith(f"vongole-candidate ({effect}); ")
