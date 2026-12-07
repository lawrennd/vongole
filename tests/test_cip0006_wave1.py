"""CIP-0006 Wave 1: reconstruction + speaker-turn admissions."""

from __future__ import annotations

import pytest

pytest.importorskip("sklearn")

from vongole.registry import get_registry
from vongole.seeds import load_seeds


@pytest.fixture(scope="module", autouse=True)
def _seeds():
    load_seeds()


WAVE1 = (
    "run_kind_reconstruction",
    "run_basis_reconstruction",
    "run_lens_reconstruction",
    "run_rebuild_speaker_turns",
)


@pytest.mark.parametrize("name", WAVE1)
def test_wave1_admitted_l1(name):
    entry = get_registry()[name]
    assert entry.highest_evidence_level() == "L1"
    assert entry.spec.outputs == "tuple"


def test_kind_reconstruction_tuple():
    from vongole.functions import verify

    out = verify.run_kind_reconstruction(
        ["alpha concern text", "beta benefit text"] * 3,
        ["concern", "benefit"] * 3,
        n_folds=2,
        min_df=1,
        verified_only=False,
        max_features=50,
    )
    assert isinstance(out, tuple) and len(out) == 6
    summary, confusion, coefs, flags, markdown, n_kept = out
    assert isinstance(summary, dict)
    assert isinstance(markdown, str)
    assert n_kept >= 2


def test_rebuild_speaker_turns_tuple():
    from vongole.functions import sequence

    turns, markdown, n_turns = sequence.run_rebuild_speaker_turns(
        documents=[
            {"filename": "a.docx", "format": "workshop", "round": "spring"}
        ],
        paragraphs_by_filename={
            "a.docx": [
                "Speaker 1: Hello.",
                "Speaker 2: A story from work.",
            ]
        },
    )
    assert n_turns >= 1
    assert isinstance(turns, list)
    assert "spoken" not in markdown.lower()


def test_restricted_list_includes_wave1():
    from vongole.registry import admitted_compute_entries

    names = {e["name"] for e in admitted_compute_entries(minimum_level="L1")}
    assert set(WAVE1) <= names
