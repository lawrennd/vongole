"""CIP-000F: repeated-run check behind ``tested`` claims."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from vongole.claims import ClaimError, claim_status, determinism
from vongole.claims.determinism import Result, check_seeds, fingerprint, run_check
from vongole.registry import clear_registry
from vongole.seeds import load_seeds

CASES = "determinism_cases:cases"


@pytest.fixture(autouse=True)
def _seeds(monkeypatch):
    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).parent))
    clear_registry()
    load_seeds()
    yield
    clear_registry()


def test_differences_are_found():
    names = [
        "steady",
        "set_order",
        "key_order",
        "reads_clock",
        "process_id",
        "fails",
        "opaque",
        "leaves_files",
    ]
    results = {r.component: r for r in run_check(names, runs=2, cases=CASES)}
    assert results["steady"] == Result("steady", "passed", runs=2, examples=2)
    # Each run has its own empty directory, and printing does no harm.
    assert results["leaves_files"].outcome == "passed"
    # The first example has one word, so only the second can differ.
    assert results["set_order"].outcome == "differed"
    assert "example 1" in results["set_order"].detail
    assert results["key_order"].outcome == "differed"
    assert results["reads_clock"].outcome == "differed"
    assert results["process_id"].outcome == "differed"
    assert results["fails"].outcome == "failed"
    assert "example 0: ValueError: no good" in results["fails"].detail
    assert results["opaque"].outcome == "failed"
    assert "cannot compare values of type object" in results["opaque"].detail


def test_a_pass_makes_a_current_claim_and_others_are_skipped():
    results = check_seeds(["add", "llm_embed", "histogram"], runs=2)
    assert [r.outcome for r in results] == ["passed", "skipped", "skipped"]
    claim = determinism.claim_from_result(results[0], author="A. Person")
    assert claim.name == "deterministic"
    assert claim.basis == "tested"
    assert claim.check == {
        "id": "repeated-runs",
        "version": "1",
        "runs": 2,
        "examples": 2,
    }
    assert "does not prove" in claim.note
    assert "numpy" in claim.packages
    assert claim_status("add", claim).state == "current"


@pytest.mark.parametrize("outcome", ["differed", "failed", "skipped"])
def test_only_a_pass_can_be_recorded(outcome):
    with pytest.raises(ClaimError, match=f"'add' .*{outcome}"):
        determinism.claim_from_result(Result("add", outcome, "why"), author="A")


def test_a_pass_without_an_imported_package_is_refused(monkeypatch):
    result = Result("sentence_split", "passed", runs=3, examples=1)
    monkeypatch.setattr(determinism, "missing_for", lambda name: {"spacy"})
    with pytest.raises(ClaimError, match="tested without spacy"):
        determinism.claim_from_result(result, author="A")
    claim = determinism.claim_from_result(result, author="A", allow_missing={"spacy"})
    assert claim.note.endswith("Tested without spacy.")


def test_components_with_stand_ins_or_outside_inputs_are_skipped():
    assert determinism.skip_reason("llm_complete") == "calls an outside service"
    assert "files" in (determinism.skip_reason("segment_dialogue_units") or "")
    assert determinism.skip_reason("add") is None
    # Extra arguments that are not functions do not rule a component out.
    assert determinism.skip_reason("run_basis_reconstruction") is None
    with pytest.raises(ClaimError, match="not an admitted component"):
        determinism.skip_reason("no_such_component")


def test_one_run_is_not_enough():
    with pytest.raises(ClaimError, match="at least two"):
        run_check(["steady"], runs=1, cases=CASES)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (1, 1.0),
        (1, True),
        (0.1 + 0.2, 0.3),
        (0.0, -0.0),
        ([1, 2], (1, 2)),
        ([1, 2], [2, 1]),
        ({"a": 1, "b": 2}, {"b": 2, "a": 1}),
        (np.array([1, 2]), np.array([[1, 2]])),
        (np.array([1], dtype="int32"), np.array([1], dtype="int64")),
        (np.array(["a"], dtype=object), np.array(["b"], dtype=object)),
        (None, "None"),
    ],
)
def test_fingerprint_tells_values_apart(a, b):
    assert fingerprint(a) != fingerprint(b)


def test_fingerprint_accepts_equal_values():
    assert fingerprint(float("nan")) == fingerprint(float("nan"))
    assert fingerprint({"x", "y"}) == fingerprint({"y", "x"})
    # Same elements, different memory layout.
    a = np.arange(6).reshape(2, 3)
    assert fingerprint(a) == fingerprint(np.asfortranarray(a))
