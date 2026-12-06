"""CIP-0004: L0 signature checks, L1 key honesty, stored evidence."""

from __future__ import annotations

import pytest

from vongole.functions import text
from vongole.registry import (
    AdmissionError,
    Property,
    Spec,
    clear_registry,
    get_registry,
    register_component,
)


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registry()
    yield
    clear_registry()


def test_l0_rejects_spec_input_missing_from_signature():
    with pytest.raises(AdmissionError, match="Spec.inputs"):
        register_component(
            "word_count_bad_spec",
            spec=Spec(
                inputs={"text": "str", "locale": "str"},
                outputs="int",
                effect="pure",
            ),
            implementation=text.word_count,
        )


def test_l1_rejects_undeclared_example_keys():
    with pytest.raises(AdmissionError, match="undeclared keys"):
        register_component(
            "word_count",
            spec=Spec(
                inputs={"text": "str"},
                outputs="int",
                effect="pure",
                properties=[Property("non_neg", lambda text, out: out >= 0)],
            ),
            implementation=text.word_count,
            examples=[{"text": "hi", "n_vq": 3}],
        )


def test_load_seeds_uses_stored_evidence_without_reverify(monkeypatch):
    """Default path loads artefact; property examples do not re-execute."""
    import vongole.registry as registry_mod
    import vongole.seeds as seeds_mod
    from vongole.evidence import default_evidence_path
    from vongole.seeds import load_seeds

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    seeds_mod._SEEDS_LOADED = False
    clear_registry()

    path = default_evidence_path()
    if not path.is_file():
        monkeypatch.setenv("VONGOLE_REVERIFY_L1", "1")
        load_seeds()
        assert path.is_file()
        clear_registry()
        seeds_mod._SEEDS_LOADED = False
        monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)

    calls = {"l1": 0}
    real_l1 = registry_mod._run_l1_properties

    def counting_l1(*args, **kwargs):
        calls["l1"] += 1
        return real_l1(*args, **kwargs)

    monkeypatch.setattr(registry_mod, "_run_l1_properties", counting_l1)
    load_seeds()
    assert "subject_vq_fit" in get_registry()
    assert calls["l1"] == 0, "stored evidence path must not re-run L1 properties"
    entry = get_registry()["subject_vq_fit"]
    assert entry.highest_evidence_level() == "L1"
    # CIP-0005: Layer-2 mppca callers carry stored L2 without re-fitting.
    grain = get_registry()["subject_grain_seed_fit"]
    assert grain.highest_evidence_level() == "L2"
    assert any(
        e.gate_id == "mppca-core-properties" and e.level == "L2"
        for e in grain.primary().evidence
    )


def test_reverify_rewrites_evidence(monkeypatch):
    import vongole.seeds as seeds_mod
    from vongole.evidence import default_evidence_path, load_evidence_artefact
    from vongole.seeds import load_seeds

    path = default_evidence_path()
    monkeypatch.setenv("VONGOLE_REVERIFY_L1", "1")
    seeds_mod._SEEDS_LOADED = False
    clear_registry()
    load_seeds()
    assert path.is_file()
    art = load_evidence_artefact()
    assert "subject_vq_fit" in art["components"]
    assert art["components"]["subject_vq_fit"]["example_count"] >= 1
