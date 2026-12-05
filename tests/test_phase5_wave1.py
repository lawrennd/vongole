"""CIP-0002 Wave 1 thin B admissions."""

from __future__ import annotations

import pytest

from vongole.harness import available_names, make_restricted_compute, run_restricted
from vongole.registry import clear_registry, get_registry
from vongole.seeds import WAVE1_PHASE5_SEEDS, deferred_seed_names, load_seeds


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registry()
    import vongole.seeds as seeds_mod

    seeds_mod._SEEDS_LOADED = False
    yield
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


def test_wave1_names_admitted_with_l1():
    load_seeds()
    names = set(get_registry())
    assert WAVE1_PHASE5_SEEDS <= names
    for name in WAVE1_PHASE5_SEEDS:
        entry = get_registry()[name]
        assert entry.highest_evidence_level() == "L1"
        assert name not in deferred_seed_names()


def test_wave1_available_under_restricted():
    compute = make_restricted_compute()
    names = available_names(compute)
    for name in WAVE1_PHASE5_SEEDS:
        assert name in names


def test_run_wordlist_floor_restricted():
    result = run_restricted(
        "run_wordlist_floor",
        quotes=["when I was young", "abstract theory"],
    )
    rows, md = result.output
    assert isinstance(rows, list) and rows
    assert rows[0]["n_hit"] >= 1
    assert "Word-list floor" in md


def test_run_question_type_stress_restricted():
    result = run_restricted(
        "run_question_type_stress",
        contexts=["Have you ever dealt with this in your work?", "ok"],
        formats=["chatbot", "workshop"],
    )
    rows, md, n_bot = result.output
    assert n_bot == 1
    assert isinstance(rows, list)
    assert "chatbot" in md.lower() or "Bot question" in md


def test_pipeline_dag_figure_restricted():
    result = run_restricted(
        "pipeline_dag_figure",
        manifest={
            "nodes": [
                {"id": "a", "title": "A", "permalink": "a", "parameters": []},
                {"id": "b", "title": "B", "permalink": "b", "parameters": []},
            ],
            "edges": [{"from": "a", "to": "b"}],
        },
    )
    fig = result.output
    assert fig["data"]
    assert "layout" in fig


def test_pipeline_stage_params_md_restricted():
    result = run_restricted(
        "pipeline_stage_params_md",
        manifest={
            "nodes": [
                {
                    "id": "s1",
                    "title": "Stage",
                    "permalink": "p",
                    "parameters": [
                        {
                            "key": "n_boot",
                            "cost_class": "cheap",
                            "multiverse_eligible": True,
                        }
                    ],
                }
            ]
        },
        stage_id="s1",
    )
    assert "| Parameter |" in result.output
    assert "`n_boot`" in result.output


def test_named_store_status_restricted(tmp_path):
    path = tmp_path / "scores.yml"
    path.write_text("[]\n", encoding="utf-8")
    result = run_restricted(
        "named_store_status",
        interface={
            "output": {
                "filename": path.name,
                "type": "yaml",
                "directory": str(tmp_path),
            }
        },
    )
    assert "output" in result.output
    assert result.output["output"]["exists"] is True
