"""CIP-0003 Waves A–E admissions and Close disposition."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from vongole.evidence import MPPCA_CORE_L2_COMPONENTS
from vongole.harness import run_restricted
from vongole.registry import LEVEL_RANK, clear_registry, get_registry
from vongole.seeds import (
    DEFERRED_SEEDS,
    OUT_OF_SCOPE_SEEDS,
    WAVE_A_DATETIME_SEEDS,
    WAVE_B_TEXT_NLP_SEEDS,
    WAVE_C_VIZ_SEEDS,
    WAVE_D_LLM_SEEDS,
    WAVE_E_GRAIN_SEEDS,
    _DROPPED_WAVE_E_UX,
    _OUT_OF_SCOPE_LYNGUINE,
    load_seeds,
)


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registry()
    import vongole.seeds as seeds_mod

    seeds_mod._SEEDS_LOADED = False
    yield
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


def test_wave_a_e_admitted():
    load_seeds()
    names = set(get_registry())
    expected = (
        WAVE_A_DATETIME_SEEDS
        | WAVE_B_TEXT_NLP_SEEDS
        | WAVE_C_VIZ_SEEDS
        | WAVE_D_LLM_SEEDS
        | WAVE_E_GRAIN_SEEDS
    )
    assert expected <= names
    for name in expected:
        assert name not in DEFERRED_SEEDS
        assert name not in OUT_OF_SCOPE_SEEDS
        level = get_registry()[name].highest_evidence_level()
        assert level is not None
        assert LEVEL_RANK[level] >= LEVEL_RANK["L1"]
        if name in MPPCA_CORE_L2_COMPONENTS:
            assert level == "L2"
        else:
            assert level == "L1"


def test_deferred_empty_after_close():
    assert DEFERRED_SEEDS == {}


def test_dataframe_and_map_out_of_scope():
    load_seeds()
    names = set(get_registry())
    for name, reason in _OUT_OF_SCOPE_LYNGUINE.items():
        assert name not in DEFERRED_SEEDS
        assert name not in names
        assert "CIP-0003 Close" in reason
    assert "ascending" in OUT_OF_SCOPE_SEEDS
    assert "map" in OUT_OF_SCOPE_SEEDS


def test_wave_e_bucket_c_dropped_not_admitted():
    load_seeds()
    names = set(get_registry())
    for name, reason in _DROPPED_WAVE_E_UX.items():
        assert name not in DEFERRED_SEEDS
        assert name not in names
        assert "bucket C" in reason or "CIP-001E" in reason


def test_addmonth_restricted():
    load_seeds()
    out = run_restricted("addmonth", value=date(2024, 3, 1)).output
    assert out == "March"


def test_identity_and_comment_list():
    load_seeds()
    assert run_restricted("identity", value=7).output == 7
    text = 'pre[c]{.comment-start id="1" author="ann" date="2024-01-01"}hi[]{.comment-end id="1"}post'
    comments, ids, *_ = run_restricted("comment_list", text=text).output
    assert comments == ["c"]
    assert ids == ["1"]


def test_sentence_split_and_summarizer():
    load_seeds()
    sents = run_restricted(
        "sentence_split", text="Hello world. How are you?"
    ).output
    assert isinstance(sents, list)
    assert len(sents) >= 2
    summary = run_restricted(
        "text_summarizer", text="One. Two. Three. Four.", fraction=0.5
    ).output
    assert isinstance(summary, str)


def test_histogram_writes(tmp_path: Path):
    load_seeds()
    path = run_restricted(
        "histogram",
        x=[1, 2, 2, 3],
        filename="h.png",
        directory=str(tmp_path),
    ).output
    assert Path(path).exists()


def test_llm_seeds_are_real_module_functions():
    load_seeds()
    from vongole.functions import llm as llm_mod

    entry = get_registry()["llm_complete"]
    assert entry.primary().callable is llm_mod.llm_complete
    assert entry.primary().module.endswith("vongole.functions.llm")
    embed = get_registry()["llm_embed"]
    assert embed.primary().callable is llm_mod.llm_embed


def test_llm_complete_via_injected_complete():
    load_seeds()
    out = run_restricted(
        "llm_complete",
        text="ping",
        complete=lambda prompt, **kwargs: f"recorded:{prompt[:32]}",
    ).output
    assert out == "recorded:ping"


def test_llm_complete_via_recorded_store():
    from vongole.harness import recorded_responses

    load_seeds()
    store = recorded_responses()
    store.record("llm_complete", "canned")
    try:
        out = run_restricted("llm_complete", text="ignored").output
        assert out == "canned"
    finally:
        store.responses.pop("llm_complete", None)


def test_grain_vq_and_fit_restricted():
    load_seeds()
    emb = [
        [1.0, 0.0],
        [0.9, 0.1],
        [0.0, 1.0],
        [0.1, 0.9],
        [0.5, 0.5],
        [0.4, 0.6],
    ]
    vq = run_restricted(
        "subject_vq_fit", embeddings=emb, n_vq=3, seed=0, force_refit=True
    ).output
    assert (
        isinstance(vq, dict)
        and len(vq) == 7
        and "vq_spec" not in vq
        and vq["n_vq"] == 3
    )
    fit = run_restricted(
        "subject_grain_fit",
        embeddings=emb,
        cluster_method="kmeans",
        n_clusters=2,
        force_refit=True,
        seed=0,
    ).output
    assert isinstance(fit, dict) and "responsibilities" in fit
    confirm = run_restricted(
        "subject_grain_confirm_split", pending_proposal={}
    ).output
    assert confirm == {
        "uq_spec": None,
        "uq_by_topic": None,
        "pending_proposal": None,
        "split_undo": None,
    }
