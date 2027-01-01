"""CIP-0002 Wave 2 distance façade admission."""

from __future__ import annotations

import sys

import pytest

from vongole.functions.distance import run_document_distance_analysis
from vongole.harness import available_names, make_restricted_compute, run_restricted
from vongole.registry import clear_registry, get_registry
from vongole.seeds import WAVE2_DISTANCE_SEEDS, deferred_seed_names, load_seeds


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registry()
    import vongole.seeds as seeds_mod

    seeds_mod._SEEDS_LOADED = False
    yield
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


def test_wave2_distance_admitted():
    load_seeds()
    assert WAVE2_DISTANCE_SEEDS <= set(get_registry())
    for name in WAVE2_DISTANCE_SEEDS:
        assert get_registry()[name].highest_evidence_level() == "L1"
        assert name not in deferred_seed_names()


def test_wave2_distance_restricted_names():
    names = available_names(make_restricted_compute())
    for name in WAVE2_DISTANCE_SEEDS:
        assert name in names


def test_run_document_distance_analysis_smoke():
    result = run_restricted(
        "run_document_distance_analysis",
        embeddings=[
            [1.0, 0.0],
            [0.9, 0.1],
            [0.1, 0.9],
            [0.0, 1.0],
        ],
        doc_ids=["d1", "d1", "d2", "d2"],
        responsibilities=[
            [1.0, 0.0],
            [0.8, 0.2],
            [0.2, 0.8],
            [0.0, 1.0],
        ],
        groups=["workshop", "workshop", "chatbot", "chatbot"],
        min_mass=0.0,
        n_perm=20,
        seed=0,
    )
    assert isinstance(result.output, tuple)
    assert len(result.output) == 18
    docs = result.output[3]
    assert set(docs) == {"d1", "d2"}
    distances = result.output[5]
    assert distances[0][1] == pytest.approx(distances[1][0])
    assert distances[0][1] > 0.1
    md = result.output[11]
    assert isinstance(md, str)


@pytest.mark.parametrize("groups", [None, ["workshop", "chatbot"]])
def test_missing_pot_raises_instead_of_returning_zeros(monkeypatch, groups):
    # None makes ``import ot`` fail, whether or not POT is installed.
    monkeypatch.setitem(sys.modules, "ot", None)
    inputs = {
        "embeddings": [[1.0, 0.0], [0.0, 1.0]],
        "doc_ids": ["d1", "d2"],
        "responsibilities": [[1.0, 0.0], [0.0, 1.0]],
        "groups": groups,
    }
    with pytest.raises(
        ImportError, match=r"POT is required for EMD.*vongole\[distance\]"
    ):
        run_document_distance_analysis(**inputs)
    with pytest.raises(ImportError, match="POT is required for EMD"):
        run_restricted("run_document_distance_analysis", **inputs)
