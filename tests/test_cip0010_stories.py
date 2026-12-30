"""CIP-0010: the stories-follow-stories test, on made-up transcripts."""

from __future__ import annotations

import json
import warnings
from typing import Any

import numpy as np
import pytest

from vongole.evidence.digest import _covered_sources
from vongole.functions.stories import run_stories_follow_stories
from vongole.harness import make_restricted_compute
from vongole.registry import get_registry
from vongole.seeds import load_seeds

STORY = "personal_experience"
OTHER = "principle"


def _columns(stories: str, *, docs: int = 1, **extra: Any) -> dict[str, Any]:
    """Two speakers taking turns; ``x`` marks a turn with a story, ``.`` without."""
    doc_ids = [f"doc{d}" for d in range(docs) for _ in stories]
    indices = [i for _ in range(docs) for i in range(len(stories))]
    quotes = [f"made-up point number {i}" for i in indices]
    return {
        "turn_doc_ids": doc_ids,
        "turn_indices": indices,
        "turn_speakers": [f"s{i % 2}" for i in indices],
        "turn_texts": [f"Well, {quote}, I think." for quote in quotes],
        "turn_facilitators": [False] * len(indices),
        "point_doc_ids": list(doc_ids),
        "point_quotes": quotes,
        "point_bases": [STORY if s == "x" else OTHER for s in stories] * docs,
        **extra,
    }


def _run(stories: str, **kwargs: Any) -> list[dict[str, Any]]:
    options = {"lookbacks": [1], "n_shuffles": 50} | kwargs
    return run_stories_follow_stories(**_columns(stories), **options)[0]


def test_rates_worked_out_by_hand():
    # Stories at 0, 1 and 4. Turns 1, 2 and 5 follow one, and only turn 1 is a story.
    (one, two) = _run("xx..x.", lookbacks=[1, 2])
    assert one["observed"] == pytest.approx(1 / 3, abs=1e-4)
    # With one other speaker, looking back two turns reaches no other turns of theirs.
    assert two["observed"] == one["observed"]
    assert (
        one["n_docs"] == 1
        and one["n_turns_with_points"] == 6
        and one["n_story_turns"] == 3
    )
    assert one["gap"] == pytest.approx(one["observed"] - one["shuffled"], abs=2e-4)


def test_a_planted_effect_is_found_and_shuffled_stories_show_none():
    planted = _run("xxxx........xxxx........", n_shuffles=300)[0]
    assert planted["gap"] > 0.25
    assert planted["p_ge_observed"] < 0.05

    rng = np.random.default_rng(1)
    gaps = [
        _run("".join(rng.permutation(list("x" * 12 + "." * 28))), n_shuffles=30)[0][
            "gap"
        ]
        for _ in range(60)
    ]
    assert abs(np.mean(gaps)) < 0.05


def test_own_stories_do_not_count():
    columns = _columns("xxxxxx")
    columns["turn_speakers"] = ["s1"] * 6
    rows, _, _ = run_stories_follow_stories(**columns, n_shuffles=5)
    assert {row["observed"] for row in rows} == {None}
    assert {row["gap"] for row in rows} == {None}


def test_the_seed_fixes_the_result():
    assert _run("xx.x..xx.x", seed=3) == _run("xx.x..xx.x", seed=3)
    assert _run("xx.x..xx.x", seed=3) != _run("xx.x..xx.x", seed=4)


def test_facilitators_and_unplaced_quotes_are_left_out():
    columns = _columns("xx.x")
    columns["turn_facilitators"] = ["true", "false", None, float("nan")]
    columns["point_quotes"][2] = "never said"
    rows, _, n_turns = run_stories_follow_stories(**columns, n_shuffles=5)
    assert rows[0]["n_turns_with_points"] == 2
    assert n_turns == 4


def test_one_story_among_several_points_makes_a_story_turn():
    columns = _columns("..")
    columns["point_doc_ids"] += ["doc0"]
    columns["point_quotes"] += ["point … number 1"]
    columns["point_bases"] += [STORY]
    rows, _, _ = run_stories_follow_stories(**columns, n_shuffles=5)
    assert rows[0]["n_turns_with_points"] == 2 and rows[0]["n_story_turns"] == 1


def test_cross_unit_only_ignores_earlier_turns_of_the_same_unit():
    units = ["u1", "u1", "u2", "u2"]
    (row,) = _run("xx.x", point_unit_ids=units, cross_unit_only="yes")
    # Only turn 2 follows a story from another unit, and it is not a story.
    assert row["observed"] == 0.0
    assert row["cross_unit_only"] is True
    with pytest.raises(ValueError, match="needs point_unit_ids"):
        _run("xx.x", cross_unit_only=True)


def test_within_topic_counts_stories_on_the_same_topic():
    (row,) = _run("xxx.", point_topics=["A", "A", "B", "B"])
    # Turn 1 follows a story on A and is one. Turn 3 follows one on B and is not.
    assert row["within_topic"] == 0.5
    # Blank topics are not a topic they share.
    assert (
        _run("xxx.", point_topics=[None, "", float("nan"), ""])[0]["within_topic"]
        is None
    )


def test_topic_comes_from_the_first_point_that_has_one():
    columns = _columns("xx", point_topics=[None, "A", "A"])
    columns["point_doc_ids"] += ["doc0"]
    columns["point_quotes"] += ["made-up point number 0"]
    columns["point_bases"] += [OTHER]
    rows, _, _ = run_stories_follow_stories(**columns, lookbacks=1, n_shuffles=5)
    assert rows[0]["within_topic"] == 1.0


def test_story_bases_can_be_chosen():
    assert _run("x.x.")[0]["n_story_turns"] == 2
    assert _run("x.x.", story_bases=OTHER)[0]["n_story_turns"] == 2
    assert _run("x.x.", story_bases=[STORY, OTHER])[0]["n_story_turns"] == 4
    assert _run("x.x.", story_bases=None)[0]["n_story_turns"] == 2


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1, 3", [1, 3]),
        (2, [2]),
        (None, [1, 2, 3, 5]),
        ("", [1, 2, 3, 5]),
        ([], [1, 2, 3, 5]),
    ],
)
def test_lookbacks(value, expected):
    assert [row["lookback"] for row in _run("xx.x", lookbacks=value)] == expected


@pytest.mark.parametrize("value", [0, [1, -2]])
def test_lookbacks_below_one_are_refused(value):
    with pytest.raises(ValueError, match="1 or more"):
        _run("xx.x", lookbacks=value)


# --- Rounds and groups ---


def _two_rounds() -> dict[str, Any]:
    rounds = ["spring"] * 4 + ["autumn"] * 4
    return _columns("xx.x", docs=2, turn_rounds=rounds, point_rounds=rounds)


def test_a_round_is_kept_and_named():
    rows, report, n_turns = run_stories_follow_stories(
        **_two_rounds(), labelled_round="spring", n_shuffles=5
    )
    assert rows[0]["n_docs"] == 1 and n_turns == 4
    assert "in round spring" in report


def test_a_round_needs_both_round_columns():
    for name in ("turn_rounds", "point_rounds"):
        columns = _two_rounds() | {name: None}
        with pytest.raises(ValueError, match="needs turn_rounds and point_rounds"):
            run_stories_follow_stories(**columns, labelled_round="spring")


def test_only_the_chosen_group_is_kept():
    groups = ["workshop", "workshop", "chatbot", "chatbot"]
    assert _run("xx.x", point_groups=groups)[0]["n_turns_with_points"] == 2
    kept = _run("xx.x", point_groups=groups, point_group="chatbot")[0]
    assert kept["n_turns_with_points"] == 2 and kept["n_story_turns"] == 1
    assert (
        _run("xx.x", point_groups=groups, point_group=None)[0]["n_turns_with_points"]
        == 4
    )


# --- Nothing to test ---


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({k: [] for k in _columns("x") if k.startswith("turn_")}, "no speaker turns"),
        ({k: [] for k in _columns("x") if k.startswith("point_")}, "no coded points"),
        ({"point_quotes": ["never said"] * 4}, "No quote was found"),
        ({"turn_facilitators": [True] * 4}, "No quote was found"),
    ],
)
def test_nothing_to_test_says_why(change, reason):
    rows, report, _ = run_stories_follow_stories(
        **(_columns("xx.x") | change), missing_hint="Run the turns stage first."
    )
    assert rows == []
    assert reason in report and report.endswith("Run the turns stage first.")


def test_empty_round_or_group_says_what_is_missing():
    columns = _two_rounds()
    assert run_stories_follow_stories(**columns, labelled_round="winter") == (
        [],
        "None of the 8 speaker turns are in round winter.",
        0,
    )
    columns["point_rounds"] = ["autumn"] * 8
    _, report, _ = run_stories_follow_stories(**columns, labelled_round="spring")
    assert report == "None of the 8 coded points are in round spring."
    _, report, _ = run_stories_follow_stories(
        **_columns("xx", point_groups=["chatbot"] * 2)
    )
    assert report == "None of the 2 coded points are from workshop."


# --- Columns ---


@pytest.mark.parametrize("name", ["turn_texts", "point_bases", "point_topics"])
def test_misaligned_columns_are_refused(name):
    columns = _columns("xx.x", point_topics=["A"] * 4)
    columns[name] = columns[name][:-1]
    with pytest.raises(ValueError, match="same length"):
        run_stories_follow_stories(**columns)


@pytest.mark.parametrize("name", list(_columns("x")))
def test_missing_columns_are_named(name):
    with pytest.raises(ValueError, match=f"Missing columns: {name}"):
        run_stories_follow_stories(**(_columns("xx") | {name: None}))


def test_text_is_not_a_column():
    with pytest.raises(ValueError, match="turn_texts must be a column"):
        run_stories_follow_stories(**(_columns("xx") | {"turn_texts": "ab"}))


def test_arrays_are_accepted():
    columns = _columns("xx.x..x")
    arrays = {name: np.asarray(values) for name, values in columns.items()}
    assert run_stories_follow_stories(**arrays) == run_stories_follow_stories(**columns)


# --- The report ---


def test_report_holds_no_quotes_and_can_be_saved():
    columns = _columns("xx.xx...x", docs=2, point_topics=["A"] * 18)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        rows, report, _ = run_stories_follow_stories(**columns, n_shuffles=10)
    assert "made-up point" not in report and "Well" not in report
    json.dumps(rows, allow_nan=False)
    assert "Within-topic counts only" in report
    assert "P is not a test of the transcripts taken together" in report
    lines = [line for line in report.splitlines() if line.startswith("|")]
    assert len(lines) == 2 + len(rows)
    assert lines[2].startswith(f"| 1 | {rows[0]['observed']:.3f} |")


def test_report_says_when_units_are_separated():
    columns = _columns("xx.x", point_unit_ids=list("abcd"))
    _, report, _ = run_stories_follow_stories(**columns, cross_unit_only=True)
    assert "from the same unit are not counted" in report
    assert "Within-topic is blank" in report


# --- Admission ---


def test_a_restricted_page_can_call_it():
    load_seeds()
    run = make_restricted_compute().gcf_("run_stories_follow_stories", data=None)
    args = _columns("xx.xx...x")
    rows, report, n_turns = run(None, args=args)
    assert (rows, report, n_turns) == run_stories_follow_stories(**args)
    spec = get_registry()["run_stories_follow_stories"].spec
    assert spec.effect == "pure-seeded"


def test_the_turn_rebuild_does_not_depend_on_it():
    covered = _covered_sources("vongole.functions.sequence")
    assert "vongole.functions.stories" not in covered
