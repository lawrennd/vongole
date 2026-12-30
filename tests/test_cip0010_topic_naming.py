"""CIP-0010: topic naming."""

from __future__ import annotations

import copy
import json

import pytest

from vongole.functions import llm
from vongole.functions.grain import naming
from vongole.registry import get_registry
from vongole.seeds import load_seeds

PROMPT = "Name these:\n<<PHRASES>>"
PHRASES = [
    "Safe cycle lanes near schools reduce conflict.",
    "Secure bike parking at stations helps commuters.",
    "Narrow paths leave cargo bikes nowhere to pass.",
]
UNNAMED = ["«Topic 0» → (unnamed 0)", "«Topic 0» → (unnamed 1)"]
LONG = "«A parent with a very long name indeed» → (unnamed 1)"


def _figure(children=UNNAMED, title="Proposed split of «Topic 0» — parent U_q (q=2)"):
    data = [
        {"name": "phrases", "mode": "markers", "x": [0.0, 1.0]},
        {"name": "parent «Topic 0»", "mode": "lines", "line": {"dash": "solid"}},
        {"name": "parent μ", "mode": "markers"},
    ]
    for i, child in enumerate(children):
        data.append(
            {"name": child, "mode": "lines", "line": {"dash": "dash"}, "x": [i]}
        )
        data.append(
            {"name": f"{child} μ", "mode": "markers+text", "text": [child], "y": [i]}
        )
    return {"data": data, "layout": {"title": title, "height": 400}}


def _state(**changes):
    state = {
        "phrases": PHRASES,
        "responsibilities": [[0.9, 0.1], [0.2, 0.8], [0.5, 0.5]],
        "focus_topic": "T0",
        "topic_labels": {"T0": UNNAMED[0], "T1": UNNAMED[1]},
        "topic_parent": {"T0": "Topic 0", "T1": "Topic 0"},
        "topic_keys": ["T0", "T1"],
        "label_prompt": PROMPT,
        "label_model": "some-model",
    }
    return {**state, **changes}


def _split(**changes):
    figure = _figure()
    pending = {
        "parent": "T0",
        "parent_label": "Topic 0",
        "children": ["T0", "T1"],
        "focus": "T0",
        "history_entry": {"parent_label": "Topic 0", "kept": 1},
    }
    return _state(
        pending_proposal={**pending, **changes},
        uq_spec=figure,
        uq_by_topic={"T0": figure, "T1": figure, "T9": {"other": True}},
    )


class Recorder:
    """Gives replies in turn, and keeps what it was asked."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, prompt, **kwargs):
        self.calls.append((prompt, kwargs))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def _named(*names):
    return Recorder(*(json.dumps({"label": name}) for name in names))


def test_admitted_as_external():
    load_seeds()
    entry = get_registry()["subject_grain_name_focus_topic"]
    assert entry.highest_evidence_level() == "L1"
    assert entry.spec.effect == "external"


def test_names_every_unnamed_topic_with_one_call_each():
    complete = _named("Cycle lanes", "Bike parking")
    labels, parent, tree, *rest = naming.subject_grain_name_focus_topic(
        **_state(), n_exemplars=1, temperature=0.4, complete=complete
    )
    assert labels == {"T0": "Cycle lanes", "T1": "Bike parking"}
    assert parent == {"T0": None, "T1": None}
    assert "Cycle lanes" in tree and "unnamed" not in tree
    assert rest == [None, None, None]
    assert PHRASES[0] in complete.calls[0][0]
    assert PHRASES[1] in complete.calls[1][0]
    assert PHRASES[1] not in complete.calls[0][0]
    kwargs = complete.calls[0][1]
    assert kwargs["model"] == "some-model"
    assert kwargs["temperature"] == 0.4
    assert "JSON" in kwargs["system_prompt"]


def test_named_topics_are_left_alone_while_others_are_unnamed():
    complete = _named("Bike parking")
    state = _state(topic_labels={"T0": "Kept", "T1": UNNAMED[1]})
    labels, *_ = naming.subject_grain_name_focus_topic(**state, complete=complete)
    assert labels == {"T0": "Kept", "T1": "Bike parking"}


def test_focus_is_renamed_when_all_have_names_and_children_follow():
    complete = _named("New")
    labels, parent, *_ = naming.subject_grain_name_focus_topic(
        **_state(
            topic_labels={"T0": "Old", "T1": "Other"},
            topic_parent={"T0": None, "T1": "Old"},
        ),
        complete=complete,
    )
    assert labels == {"T0": "New", "T1": "Other"}
    assert parent == {"T0": None, "T1": "New"}


def test_no_topics_makes_no_call():
    labels, parent, tree, *_ = naming.subject_grain_name_focus_topic(
        **_state(topic_labels=None, topic_keys=None, focus_topic="T0"),
        complete=Recorder(),
    )
    assert labels == {"T0": "T0"}
    assert "T0" in tree


@pytest.mark.parametrize("model", ["stub", " Offline ", "", None])
def test_offline_models_make_no_call(model):
    labels, *_ = naming.subject_grain_name_focus_topic(
        **_state(label_model=model), complete=Recorder()
    )
    assert labels["T0"] == "Safe cycle lanes near schools reduce"


@pytest.mark.parametrize(
    "reply",
    ["Bike lanes", '```json\n{"title": "Bike lanes"}\n```', '"Bike lanes"\nmore'],
)
def test_other_forms_of_reply_are_read(reply):
    state = _state(topic_labels={"T0": "Old"}, topic_keys=["T0"])
    labels, *_ = naming.subject_grain_name_focus_topic(
        **state, complete=Recorder(reply)
    )
    assert labels["T0"] == "Bike lanes"


@pytest.mark.parametrize(
    "reply",
    ["", "  ", None, "?", '{"label": ""}', '{"label": null}', "{}", "[]", "```\n```"],
)
def test_reply_without_a_name_is_an_error(reply):
    state = _split()
    before = copy.deepcopy(state)
    # The first topic is named; the second reply is no use.
    complete = Recorder('{"label": "Cycle lanes"}', reply)
    with pytest.raises(ValueError, match="T1 .*no usable name"):
        naming.subject_grain_name_focus_topic(**state, complete=complete)
    assert state == before


def test_failed_call_is_an_error():
    state = _split()
    before = copy.deepcopy(state)
    complete = Recorder('{"label": "Cycle lanes"}', TimeoutError("too slow"))
    with pytest.raises(RuntimeError, match="T1 .*too slow") as info:
        naming.subject_grain_name_focus_topic(**state, complete=complete)
    assert isinstance(info.value.__cause__, TimeoutError)
    assert state == before


def test_default_completion_is_the_shared_one(monkeypatch):
    complete = _named("A", "B")
    monkeypatch.setattr(llm, "_default_complete", complete)
    labels, *_ = naming.subject_grain_name_focus_topic(**_state())
    assert labels == {"T0": "A", "T1": "B"}


def test_pending_split_is_relabelled_without_moving_anything():
    state = _split()
    before = copy.deepcopy(state)
    *_, spec, by_topic, pending = naming.subject_grain_name_focus_topic(
        **state, complete=_named("Cycle lanes", "Bike parking")
    )
    assert state == before
    assert [t["name"] for t in spec["data"]] == [
        "phrases",
        "parent «Topic 0»",
        "parent μ",
        "Cycle lanes",
        "Cycle lanes μ",
        "Bike parking",
        "Bike parking μ",
    ]
    assert spec["data"][4]["text"] == ["Cycle lanes"]
    assert spec["layout"]["title"]["text"].endswith("— parent U_q (q=2)")

    def geometry(figure):
        return [
            {k: v for k, v in t.items() if k not in {"name", "text"}}
            for t in figure["data"]
        ]

    assert geometry(spec) == geometry(state["uq_spec"])
    assert by_topic == {"T0": spec, "T1": spec, "T9": {"other": True}}
    assert pending["parent_label"] == "Topic 0"
    assert pending["history_entry"] == {"parent_label": "Topic 0", "kept": 1}


def test_parent_name_on_the_chart():
    # An unnamed parent is shortened, so that placeholders are never nested.
    *_, spec, _, pending = naming.subject_grain_name_focus_topic(
        **_split(parent_label=f"«{UNNAMED[0]}» → (unnamed 0)", history_entry=None),
        complete=_named("A", "B"),
    )
    assert pending["parent_label"] == "Topic 0"
    assert "unnamed" not in spec["layout"]["title"]["text"]
    # A parent that is still a topic has its live name.
    state = _split(parent="T2")
    state["topic_labels"]["T2"] = "Transport"
    state["topic_keys"] = ["T0", "T1", "T2"]
    *_, pending = naming.subject_grain_name_focus_topic(
        **state, complete=_named("A", "B")
    )
    assert pending["parent_label"] == "Transport"


def test_chart_is_found_by_topic_or_left_out():
    state = _split()
    state["uq_spec"] = None
    *_, spec, by_topic, _ = naming.subject_grain_name_focus_topic(
        **state, complete=_named("A", "B")
    )
    assert spec["data"][3]["name"] == "A" and by_topic["T1"] is spec
    state["uq_by_topic"] = None
    *_, spec, by_topic, pending = naming.subject_grain_name_focus_topic(
        **state, complete=_named("A", "B")
    )
    assert (spec, by_topic, pending) == (None, None, state["pending_proposal"])
    state = _split(children=[])
    *_, spec, _, _ = naming.subject_grain_name_focus_topic(
        **state, complete=_named("A", "B")
    )
    assert spec is state["uq_spec"]


def test_relabel_accepts_incomplete_figures():
    relabel = naming.relabel_proposed_split_plotly_spec
    assert relabel(None, child_labels=["A"]) is None
    assert relabel({}, child_labels=["A"]) == {}
    out = relabel({"layout": {"title": {"text": "x", "x": 1}}}, child_labels=["A"])
    assert out["layout"]["title"] == {
        "text": "Proposed split of «parent» — parent U_q",
        "x": 1,
    }
    # More traces than names, and one that is not a trace.
    figure = _figure()
    figure["data"].append("?")
    names = [t["name"] for t in relabel(figure, child_labels=["A"])["data"][:-1]]
    assert names[3:] == ["A", "A μ", UNNAMED[1], f"{UNNAMED[1]} μ"]


@pytest.mark.parametrize(
    ("label", "short"),
    [
        ("Short  name", "Short name"),
        ("x" * 40, "x" * 27 + "…"),
        (LONG, "«A parent with…→ (unnamed 1)"),
    ],
)
def test_long_labels_are_shortened(label, short):
    assert naming._clip_label(label) == short
    assert len(short) <= 28
