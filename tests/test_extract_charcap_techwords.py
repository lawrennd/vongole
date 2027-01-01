"""llm_extract_phrases honours char_cap, tech-term filter, and strict kwargs."""

import pytest

from vongole.functions.phrases import (
    llm_extract_phrases,
    parse_extraction_payload,
    phrase_has_term,
)


def _capture():
    seen = {}

    def complete(prompt, **kwargs):
        seen["prompt"] = prompt
        seen["temperature"] = kwargs.get("temperature")
        return "people worry about losing their jobs\nrobots will take over factories"

    return seen, complete


def test_char_cap_truncates_prompt_text():
    seen, complete = _capture()
    text = "a" * 7000 + "TAIL"
    llm_extract_phrases(
        text,
        prompt_template="<<TEXT>>",
        kinds="concern",
        complete=complete,
        char_cap=8000,
    )
    assert seen["prompt"].endswith("TAIL")
    llm_extract_phrases(
        text,
        prompt_template="<<TEXT>>",
        kinds="concern",
        complete=complete,
        char_cap=500,
    )
    assert len(seen["prompt"]) == 500


def test_char_cap_default_and_disabled():
    seen, complete = _capture()
    text = "b" * 5000
    llm_extract_phrases(
        text, prompt_template="<<TEXT>>", kinds="concern", complete=complete
    )
    assert len(seen["prompt"]) == 4000
    llm_extract_phrases(
        text,
        prompt_template="<<TEXT>>",
        kinds="concern",
        complete=complete,
        char_cap=0,
    )
    assert len(seen["prompt"]) == 5000


def test_tech_words_drop_phrases():
    _, complete = _capture()
    _, phrases = llm_extract_phrases(
        "some text",
        prompt_template="<<TEXT>>",
        kinds="concern",
        complete=complete,
        tech_words=["robot", "robots"],
    )
    assert [p["phrase"] for p in phrases] == ["people worry about losing their jobs"]


def test_phrase_has_term_whole_word():
    assert phrase_has_term("fears about AI in schools", ["ai"])
    assert not phrase_has_term("fears about rain in schools", ["ai"])
    assert phrase_has_term("use of gene-edit crops", ["gene-edit"])
    assert phrase_has_term("stem cell research ethics", "stem cell, gm")
    assert not phrase_has_term("anything at all here", None)


def test_phrase_has_term_hyphens_and_plurals():
    assert phrase_has_term("worries about gene-editing crops", ["gene editing"])
    assert phrase_has_term("machine-learning bias in hiring", ["machine learning"])
    assert phrase_has_term("stem cell banks", ["stem-cell"])
    for phrase, term in [
        ("robots replacing jobs", "robot"),
        ("opaque algorithms deciding benefits", "algorithm"),
        ("drones over farmland", "drone"),
        ("destroying embryos", "embryo"),
    ]:
        assert phrase_has_term(phrase, [term]), phrase
    assert not phrase_has_term("robotics-free zone", ["robot"])
    assert not phrase_has_term("losing local dialects", ["ai"])


def test_parse_payload_tech_words():
    kept = parse_extraction_payload(
        "nuclear waste stored near homes\nloss of trust in government",
        kind="concern",
        sentinel="NO_CONCERN",
        tech_words=["nuclear"],
    )
    assert [p["phrase"] for p in kept] == ["loss of trust in government"]


def test_llm_extract_phrases_rejects_unknown_kwargs():
    _, complete = _capture()
    with pytest.raises(TypeError, match="tech_word_typo"):
        llm_extract_phrases(
            "some text",
            prompt_template="<<TEXT>>",
            kinds="concern",
            complete=complete,
            tech_word_typo=["ai"],
        )
    # Empty text still validates kwargs before returning early.
    with pytest.raises(TypeError, match="bogus_knob"):
        llm_extract_phrases(
            "   ",
            prompt_template="<<TEXT>>",
            kinds="concern",
            complete=complete,
            bogus_knob=123,
        )
    # Bare 'sentinel_' with no kind suffix is also rejected.
    with pytest.raises(TypeError, match="sentinel_"):
        llm_extract_phrases(
            "some text",
            prompt_template="<<TEXT>>",
            kinds="concern",
            complete=complete,
            sentinel_="NONE",
        )


def test_llm_extract_phrases_allows_sentinel_kwargs():
    _, complete = _capture()
    payload, phrases = llm_extract_phrases(
        "some text",
        prompt_template="<<TEXT>> {{ sentinel }}",
        kinds="concern",
        complete=lambda *_a, **_k: "CUSTOM_SENTINEL",
        sentinel_concern="CUSTOM_SENTINEL",
        sentinel="FALLBACK_SENTINEL",
    )
    assert payload == {"concern": "CUSTOM_SENTINEL"}
    assert phrases == []
