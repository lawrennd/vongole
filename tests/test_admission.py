"""Admission API accept/reject paths (CIP-0001 Phase 2b)."""

from __future__ import annotations

import pytest

from vongole.functions import text
from vongole.registry import (
    AdmissionError,
    Property,
    Spec,
    access_namespace,
    clear_registry,
    get_component,
    get_registry,
    register_component,
    set_access_namespace,
)


@pytest.fixture(autouse=True)
def _clean_registry():
    clear_registry()
    yield
    clear_registry()


def test_register_accepts_free_function_with_l0_l1():
    entry = register_component(
        "word_count",
        spec=Spec(
            inputs={"text": "str"},
            outputs="int",
            effect="pure",
            properties=[
                Property("non_negative", lambda text, out: out >= 0),
            ],
        ),
        implementation=text.word_count,
        examples=[{"text": "one two"}, {"text": ""}],
        provenance={"design": "test", "body": "human"},
    )
    assert entry.name == "word_count"
    assert entry.highest_evidence_level() == "L1"
    assert "word_count" in get_registry()
    assert get_component("word_count") is entry


def test_reject_duplicate_name():
    register_component(
        "word_count",
        spec=Spec(inputs={"text": "str"}, outputs="int", effect="pure"),
        implementation=text.word_count,
    )
    with pytest.raises(AdmissionError, match="already admitted"):
        register_component(
            "word_count",
            spec=Spec(inputs={"text": "str"}, outputs="int", effect="pure"),
            implementation=text.word_count,
        )


def test_reject_lynguine_shadow():
    set_access_namespace({"today", "render_liquid"})
    assert "today" in access_namespace()
    with pytest.raises(AdmissionError, match="shadows lynguine"):
        register_component(
            "today",
            # Spec must match the free-function signature (L0); shadow check
            # still fires because the name collides with the access namespace.
            spec=Spec(inputs={"text": "str"}, outputs="str", effect="pure"),
            implementation=text.word_count,
        )


def test_reject_context_true():
    with pytest.raises(AdmissionError, match="context-bound"):
        register_component(
            "word_count",
            spec=Spec(inputs={"text": "str"}, outputs="int", effect="pure"),
            implementation=text.word_count,
            context=True,
        )


def test_reject_bound_method():
    class Host:
        def method(self, text: str) -> int:
            return len(text)

    with pytest.raises(AdmissionError, match="bound methods"):
        register_component(
            "host_method",
            spec=Spec(inputs={"text": "str"}, outputs="int", effect="pure"),
            implementation=Host().method,
        )


def test_reject_unknown_effect():
    with pytest.raises(AdmissionError, match="effect class"):
        register_component(
            "word_count",
            spec=Spec(inputs={"text": "str"}, outputs="int", effect="magic"),
            implementation=text.word_count,
        )


def test_reject_foreign_module():
    def outside(text: str) -> int:
        return 0

    outside.__module__ = "someone_else.helpers"
    with pytest.raises(AdmissionError, match="import allowlist"):
        register_component(
            "outside_fn",
            spec=Spec(inputs={"text": "str"}, outputs="int", effect="pure"),
            implementation=outside,
        )


def test_l1_property_failure_blocks_admission():
    with pytest.raises(AdmissionError, match="L1 property"):
        register_component(
            "word_count",
            spec=Spec(
                inputs={"text": "str"},
                outputs="int",
                effect="pure",
                properties=[
                    Property("always_fail", lambda text, out: False),
                ],
            ),
            implementation=text.word_count,
            examples=[{"text": "hi"}],
        )
