"""Do speakers draw on experience more often after someone else has? (CIP-0010)

Coded points are placed on the speaker turns that contain their quotes. The test
then asks how often a turn rests on experience when a different speaker did so
shortly before, and compares that with shuffles inside each transcript.

It is a separate module so that evidence and claims for the turn rebuild in
``sequence.py`` stay valid.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .distance import _jsonable
from .sequence import EXPERIENCE_BASES, _as_int, _quote_in_text

__all__ = ["run_stories_follow_stories"]

LOOKBACKS = (1, 2, 3, 5)


def _is_blank(value: Any) -> bool:
    return (
        value is None or value == "" or (isinstance(value, float) and math.isnan(value))
    )


def _text(value: Any) -> str:
    return "" if _is_blank(value) else str(value)


def _flag(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "on", "1"}
    return not _is_blank(value) and bool(value)


def _rows(**columns: Any) -> list[dict[str, Any]]:
    """Turn aligned columns into records. Optional columns are passed as None."""
    values: dict[str, list[Any]] = {}
    for name, column in columns.items():
        if column is None:
            continue
        if isinstance(column, (str, Mapping)):
            raise ValueError(
                f"{name} must be a column of values, not {type(column).__name__}."
            )
        values[name] = list(column)
    lengths = {name: len(column) for name, column in values.items()}
    if len(set(lengths.values())) > 1:
        raise ValueError(f"Columns must have the same length, got {lengths}.")
    return [dict(zip(values, row)) for row in zip(*values.values())]


def _require(**columns: Any) -> None:
    missing = [name for name, column in columns.items() if column is None]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}.")


def _names(value: Any) -> list[str]:
    parts = value.split(",") if isinstance(value, str) else list(value)
    return [str(part).strip() for part in parts if str(part).strip()]


def _lookbacks(value: Any) -> list[int]:
    if _is_blank(value):
        return list(LOOKBACKS)
    parts = _names(value) if not isinstance(value, (int, float)) else [value]
    out = [int(part) for part in parts] or list(LOOKBACKS)
    if min(out) < 1:
        raise ValueError(f"lookbacks must be 1 or more, got {out}.")
    return out


def _turns_with_points(
    turns: Sequence[Mapping[str, Any]],
    points: Sequence[Mapping[str, Any]],
    bases: frozenset[str],
) -> dict[str, list[dict[str, Any]]]:
    """Participants' turns that carry a point, in order, for each transcript.

    A point goes to the first turn in its transcript that contains its quote.
    """
    by_doc: dict[str, list[Mapping[str, Any]]] = {}
    for turn in turns:
        by_doc.setdefault(_text(turn["turn_doc_ids"]), []).append(turn)

    placed: dict[tuple[str, int], dict[str, Any]] = {}
    for point in points:
        doc = _text(point["point_doc_ids"])
        quote = _text(point["point_quotes"])
        turn = next(
            (
                t
                for t in by_doc.get(doc, ())
                if _quote_in_text(quote, _text(t["turn_texts"]))
            ),
            None,
        )
        if turn is None or _flag(turn["turn_facilitators"]):
            continue
        index = int(turn["turn_indices"])
        topic = point.get("point_topics")
        record = placed.setdefault(
            (doc, index),
            {
                "speaker": _text(turn["turn_speakers"]),
                "unit": _text(point.get("point_unit_ids")),
                "topic": None,
                "story": False,
            },
        )
        if _text(point["point_bases"]).strip() in bases:
            record["story"] = True
        if record["topic"] is None and not _is_blank(topic):
            record["topic"] = topic

    out: dict[str, list[dict[str, Any]]] = {}
    for doc, index in sorted(placed):
        out.setdefault(doc, []).append(placed[doc, index])
    return out


def _rate_after_story(story: np.ndarray, earlier: Sequence[Sequence[int]]) -> float:
    """Share of stories among turns with a story in their ``earlier`` turns."""
    follows = [i for i, before in enumerate(earlier) if any(story[j] for j in before)]
    if not follows:
        return float("nan")
    return sum(bool(story[i]) for i in follows) / len(follows)


def _earlier_turns(
    records: Sequence[Mapping[str, Any]],
    lookback: int,
    *,
    cross_unit_only: bool = False,
    same_topic: bool = False,
) -> list[list[int]]:
    """For each turn, the earlier turns within ``lookback`` that can count."""

    def counts(now: Mapping[str, Any], before: Mapping[str, Any]) -> bool:
        if before["speaker"] == now["speaker"]:
            return False
        if cross_unit_only and before["unit"] == now["unit"]:
            return False
        return not same_topic or (
            now["topic"] is not None and before["topic"] == now["topic"]
        )

    return [
        [j for j in range(max(0, i - lookback), i) if counts(now, records[j])]
        for i, now in enumerate(records)
    ]


def _shuffled_rates(
    records: Sequence[Mapping[str, Any]],
    earlier: Sequence[Sequence[int]],
    n_shuffles: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Rates after shuffling stories among each speaker's own turns."""
    story = np.array([r["story"] for r in records])
    speakers = np.array([r["speaker"] for r in records])
    own_turns = [np.where(speakers == s)[0] for s in np.unique(speakers)]
    out = np.empty(n_shuffles)
    for i in range(n_shuffles):
        shuffled = story.copy()
        for turns in own_turns:
            shuffled[turns] = rng.permutation(story[turns])
        out[i] = _rate_after_story(shuffled, earlier)
    return out


def _mean(values: Any) -> float:
    """Mean of the finite values, or NaN if there are none."""
    array = np.asarray(values, float)
    array = array[np.isfinite(array)]
    return float(np.mean(array)) if array.size else float("nan")


def _rounded(value: float) -> float | None:
    return round(value, 4) if np.isfinite(value) else None


def _result_row(
    transcripts: Mapping[str, Sequence[Mapping[str, Any]]],
    lookback: int,
    *,
    n_shuffles: int,
    cross_unit_only: bool,
    rng: np.random.Generator,
) -> dict[str, Any]:
    observed, shuffled, share_above, within_topic = [], [], [], []
    for records in transcripts.values():
        story = np.array([r["story"] for r in records])
        earlier = _earlier_turns(records, lookback, cross_unit_only=cross_unit_only)
        rate = _rate_after_story(story, earlier)
        rates = _shuffled_rates(records, earlier, n_shuffles, rng)
        observed.append(rate)
        shuffled.append(_mean(rates))
        if np.isfinite(rate):
            share_above.append(np.mean(rates >= rate))
        if any(r["topic"] is not None for r in records):
            on_topic = _earlier_turns(records, lookback, same_topic=True)
            within_topic.append(_rate_after_story(story, on_topic))
    n_turns = sum(len(records) for records in transcripts.values())
    return {
        "lookback": lookback,
        "cross_unit_only": cross_unit_only,
        "n_docs": len(transcripts),
        "n_turns_with_points": n_turns,
        "n_story_turns": sum(r["story"] for rs in transcripts.values() for r in rs),
        "observed": _rounded(_mean(observed)),
        "shuffled": _rounded(_mean(shuffled)),
        "gap": _rounded(_mean(observed) - _mean(shuffled)),
        "p_ge_observed": _rounded(_mean(share_above)),
        "within_topic": _rounded(_mean(within_topic)),
    }


def _report(rows: Sequence[Mapping[str, Any]], *, n_shuffles: int, scope: str) -> str:
    first = rows[0]
    has_topics = any(row["within_topic"] is not None for row in rows)
    unit_note = (
        " Earlier turns from the same unit are not counted."
        if first["cross_unit_only"]
        else ""
    )
    topic_note = (
        "Within-topic counts only earlier stories on this turn's topic, so that a topic "
        "that invites stories is not mistaken for uptake."
        if has_topics
        else "Within-topic is blank because the points carry no topics, or no story "
        "follows another on the same topic."
    )
    keys = ("lookback", "observed", "shuffled", "gap", "p_ge_observed", "within_topic")

    def cell(value: Any) -> str:
        if value is None:
            return "—"
        return f"{value:.3f}" if isinstance(value, float) else str(value)

    table = [
        "| L | observed | shuffled | gap | P(null ≥ obs) | within-topic |",
        "| --- | --- | --- | --- | --- | --- |",
        *("| " + " | ".join(cell(row[key]) for key in keys) + " |" for row in rows),
    ]
    return (
        f"**{first['n_docs']} transcripts**{scope}, with {first['n_turns_with_points']} "
        f"participant turns that carry a point, {first['n_story_turns']} of them a story "
        "(a point that rests on experience).\n\n"
        "Observed is the share of turns that are stories, among turns where a *different* "
        "participant told one in the previous L turns. Only participants' turns that carry a "
        f"point are counted.{unit_note} Shuffled is the same share after {n_shuffles} shuffles "
        "of each speaker's stories among their own turns, which keeps each speaker's rate. "
        "Every figure is a mean over transcripts, so P is not a test of the transcripts taken "
        "together. No quotes are stored.\n\n"
        f"{topic_note}\n\n" + "\n".join(table)
    )


def run_stories_follow_stories(
    turn_doc_ids: Any,
    turn_indices: Any,
    turn_speakers: Any,
    turn_texts: Any,
    turn_facilitators: Any,
    point_doc_ids: Any,
    point_quotes: Any,
    point_bases: Any,
    point_unit_ids: Any = None,
    point_topics: Any = None,
    *,
    turn_rounds: Any = None,
    point_rounds: Any = None,
    point_groups: Any = None,
    labelled_round: str | None = None,
    point_group: str | None = "workshop",
    story_bases: Any = None,
    lookbacks: Any = LOOKBACKS,
    n_shuffles: int = 500,
    seed: int = 0,
    cross_unit_only: bool = False,
    missing_hint: str | None = None,
) -> tuple[list[dict[str, Any]], str, int]:
    """Test whether a story makes a story by the next speakers more likely.

    The ``turn_`` columns align with each other, and so do the ``point_`` columns.
    ``labelled_round`` keeps one round of both. ``point_group`` keeps one group of
    points, if ``point_groups`` is passed. A point is a story if its basis is in
    ``story_bases``, by default personal or others' experience.

    Returns the rows, a report without quotes, and the number of turns. If there is
    nothing to test, the rows are empty and the report says why, followed by
    ``missing_hint``.
    """
    _require(
        turn_doc_ids=turn_doc_ids,
        turn_indices=turn_indices,
        turn_speakers=turn_speakers,
        turn_texts=turn_texts,
        turn_facilitators=turn_facilitators,
        point_doc_ids=point_doc_ids,
        point_quotes=point_quotes,
        point_bases=point_bases,
    )
    wanted = _text(labelled_round).strip()
    if wanted and (turn_rounds is None or point_rounds is None):
        raise ValueError("labelled_round needs turn_rounds and point_rounds.")
    cross_unit_only = _flag(cross_unit_only)
    if cross_unit_only and point_unit_ids is None:
        raise ValueError("cross_unit_only needs point_unit_ids.")
    looks = _lookbacks(lookbacks)
    n_shuffles = max(1, _as_int(n_shuffles, 500))
    bases = (
        EXPERIENCE_BASES if _is_blank(story_bases) else frozenset(_names(story_bases))
    )

    turns = _rows(
        turn_doc_ids=turn_doc_ids,
        turn_indices=turn_indices,
        turn_speakers=turn_speakers,
        turn_texts=turn_texts,
        turn_facilitators=turn_facilitators,
        turn_rounds=turn_rounds,
    )
    points = _rows(
        point_doc_ids=point_doc_ids,
        point_quotes=point_quotes,
        point_bases=point_bases,
        point_unit_ids=point_unit_ids,
        point_topics=point_topics,
        point_rounds=point_rounds,
        point_groups=point_groups,
    )

    def nothing(reason: str, n_turns: int = 0) -> tuple[list[dict[str, Any]], str, int]:
        return [], f"{reason} {_text(missing_hint)}".strip(), n_turns

    group = _text(point_group).strip() if point_groups is not None else ""
    scope = ""
    if wanted:
        scope = f" in round {wanted}"
    if not turns:
        return nothing("There are no speaker turns.")
    if not points:
        return nothing("There are no coded points.")
    n_all_turns, n_all_points = len(turns), len(points)
    if wanted:
        turns = [t for t in turns if _text(t["turn_rounds"]) == wanted]
        points = [p for p in points if _text(p["point_rounds"]) == wanted]
    if group:
        points = [p for p in points if _text(p["point_groups"]) == group]
    if not turns:
        return nothing(f"None of the {n_all_turns} speaker turns are{scope}.")
    if not points:
        of_group = f" from {group}" if group else ""
        return nothing(f"None of the {n_all_points} coded points are{of_group}{scope}.")

    transcripts = _turns_with_points(turns, points, bases)
    if not transcripts:
        return nothing("No quote was found in a participant's turn.", len(turns))

    rng = np.random.default_rng(_as_int(seed, 0))
    rows = [
        _result_row(
            transcripts,
            lookback,
            n_shuffles=n_shuffles,
            cross_unit_only=cross_unit_only,
            rng=rng,
        )
        for lookback in looks
    ]
    return (
        _jsonable(rows),
        _report(rows, n_shuffles=n_shuffles, scope=scope),
        len(turns),
    )
