"""CIP-0006 Wave 2: llm_extract_phrases + segment_dialogue_units admissions."""

from __future__ import annotations

import pytest

from vongole.registry import get_registry
from vongole.seeds import CIP0006_WAVE2_SEEDS, load_seeds


@pytest.fixture(scope="module", autouse=True)
def _seeds():
    load_seeds()


WAVE2 = tuple(sorted(CIP0006_WAVE2_SEEDS))


@pytest.mark.parametrize("name", WAVE2)
def test_wave2_admitted_l1(name):
    entry = get_registry()[name]
    assert entry.highest_evidence_level() == "L1"


def test_llm_extract_phrases_tuple_with_stub():
    from vongole.functions import phrases

    def complete(prompt: str, **kwargs):
        if "benefit" in prompt.lower() and "NO_BENEFIT" in prompt:
            return "benefit of faster charging overnight"
        return "concern about battery life in products"

    payload, out = phrases.llm_extract_phrases(
        "People worried about battery life and liked fast charging.",
        prompt_template=(
            "Extract {{ kind }} phrases from:\n<<TEXT>>\n"
            "If none, reply {{ sentinel }}."
        ),
        kinds=["concern", "benefit"],
        complete=complete,
        chunk_id="c1",
        participant_id="p1",
        round="spring",
    )
    assert set(payload) == {"concern", "benefit"}
    assert len(out) >= 2
    kinds = {row["kind"] for row in out}
    assert kinds == {"concern", "benefit"}
    assert out[0]["doc_id"] == "spring::p1"


def test_llm_extract_phrases_requires_prompt():
    from vongole.functions import phrases

    with pytest.raises(ValueError, match="prompt_template"):
        phrases.llm_extract_phrases("text", prompt_template="", kinds=["concern"])


def test_segment_dialogue_units_stamps_doc_id():
    from vongole.functions import phrases

    def segment(path: str, **kwargs):
        return [
            {
                "text": "Speaker said something substantive about the product.",
                "participant_id": "p1",
                "word_count": 8,
            }
        ]

    out = phrases.segment_dialogue_units(
        "ws.docx",
        segment=segment,
        round="spring",
        format="chatbot",
    )
    assert len(out) == 1
    assert out[0]["doc_id"] == "spring::p1"


def test_restricted_list_includes_wave2():
    from vongole.registry import admitted_compute_entries

    names = {e["name"] for e in admitted_compute_entries(minimum_level="L1")}
    assert set(WAVE2) <= names


def test_wave2_names_not_in_access_namespace():
    from vongole.registry import access_namespace

    reserved = access_namespace()
    assert "llm_extract_phrases" not in reserved
    assert "segment_dialogue_units" not in reserved
    assert "stamp_dialogue_doc_ids" not in reserved
