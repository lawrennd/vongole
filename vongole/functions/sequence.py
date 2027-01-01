"""Speaker-turn rebuild for workshop transcripts (CIP-0006 Wave 1).

Access rebuilds labelled workshop speaker turns with Jess ``Labels``.
``run_rebuild_speaker_turns`` takes declared documents + paragraphs and
returns turns, markdown, n_turns (no spoken text in markdown).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .distance import _jsonable

__all__ = [
    "Labels",
    "build_turns",
    "is_labelled",
    "run_rebuild_speaker_turns",
    "speaker_key",
]

EXPERIENCE_BASES = frozenset({"personal_experience", "others_experience"})


def _qnorm(value: Any) -> str:
    return re.sub(
        r"\s+",
        " ",
        re.sub(r"[^a-z0-9' ]+", " ", str(value or "").lower().replace("’", "'")),
    ).strip()


def _as_int(value: Any, default: int) -> int:
    if value is None or value == "":
        return int(default)
    try:
        f = float(value)
    except (TypeError, ValueError):
        return int(default)
    if not np.isfinite(f):
        return int(default)
    return int(f)


class Labels:
    """Speaker-label patterns from facilitator names (Jess ``access.Labels``).

    ``Speaker N`` / ``S2`` / listed names / ``Facilitator``, case-insensitive.
    Tab counts as a separator. Mid-paragraph splits on `` Speaker N: ``.
    """

    def __init__(
        self,
        facilitator_names: Sequence[str] | None = None,
        facilitator_patterns: Sequence[str] | None = None,
    ) -> None:
        names = [
            re.escape(str(n).strip())
            for n in (facilitator_names or [])
            if str(n).strip()
        ]
        extra = [str(p) for p in (facilitator_patterns or []) if str(p).strip()]
        fac = "|".join(["Facilitator"] + names + extra) or "Facilitator"
        self.label = re.compile(
            r"^\s*(Speaker\s*\d+|S\d+|" + fac + r")\s*[:\-–.\t]",
            re.I,
        )
        self.facilitator = re.compile(
            r"^\s*(" + fac + r")\s*[:\-–.\t]",
            re.I,
        )
        self.inner = re.compile(
            r"\s(?=(?:Speaker\s*\d+|S\d+|" + fac + r")\s*:\s)",
            re.I,
        )

    def split_turns(self, par: str) -> list[str]:
        return [x.strip() for x in self.inner.split(par) if x.strip()]


def speaker_key(label: str) -> str:
    key = re.sub(r"\s+", "", str(label or "").lower())
    if key.startswith("speaker"):
        return "s" + key[len("speaker") :]
    return key


def is_labelled(
    paragraphs: Sequence[str],
    *,
    min_share: float = 0.5,
    facilitator_names: Sequence[str] | None = None,
    labels: Labels | None = None,
) -> bool:
    """True when at least ``min_share`` of nonempty paragraphs carry a speaker label."""
    rules = labels or Labels(facilitator_names)
    nonempty = [p for p in paragraphs if str(p).strip()]
    if not nonempty:
        return False
    n_lab = sum(
        1 for p in nonempty if rules.label.match(str(p).strip())
    )
    return (n_lab / len(nonempty)) >= float(min_share)


def build_turns(
    paragraphs: Sequence[str],
    *,
    doc_id: str,
    facilitator_names: Sequence[str] | None = None,
    treat_speaker_1_as_facilitator: bool = True,
    labels: Labels | None = None,
) -> list[dict[str, Any]]:
    """Rebuild speaker turns (Jess ``build_turns``: mid-paragraph split, no collapse).

    Output has ``doc_id``, ``turn_id``, ``turn_i``, ``speaker``, ``facilitator``,
    ``text``. Speaker keys are ``s1`` / ``s2`` / normalised names.
    """
    rules = labels or Labels(facilitator_names)
    turns: list[dict[str, Any]] = []
    for raw in paragraphs:
        line = str(raw or "").replace("\xa0", " ")
        if not line.strip():
            continue
        for piece in rules.split_turns(line):
            match = rules.label.match(piece)
            if match:
                label = re.sub(r"\s+", " ", match.group(1)).strip()
                speaker = speaker_key(label)
                is_fac = bool(rules.facilitator.match(piece))
                if treat_speaker_1_as_facilitator and speaker == "s1":
                    is_fac = True
                turns.append(
                    {
                        "doc_id": doc_id,
                        "speaker": speaker,
                        "facilitator": is_fac,
                        "text": piece[match.end() :].strip(),
                    }
                )
            elif turns:
                turns[-1]["text"] += " " + piece
    for i, turn in enumerate(turns):
        turn["turn_i"] = i
        turn["turn_id"] = f"{doc_id}::{i:04d}"
    return turns


def _quote_in_text(quote: str, text: str) -> bool:
    q = _qnorm(quote)
    if not q:
        return False
    src = _qnorm(text)
    if f" {q} " in f" {src} ":
        return True
    parts = [p for p in re.split(r"\s*(?:…|\.\.\.)\s*", str(quote)) if _qnorm(p)]
    return bool(parts) and all(_qnorm(p) in src for p in parts)




def _turns_assess_markdown(
    *,
    n_workshop: int,
    n_labelled: int,
    n_unlabelled: int,
    n_missing: int,
    min_share: float,
    n_turns: int,
    by_round: Mapping[str, int],
    n_names: int,
    coverage: Sequence[Mapping[str, Any]],
    examples: Sequence[Mapping[str, Any]],
) -> str:
    """Counts, per-file labelling, and structure-only example turns.

    Filenames are roster paths. Spoken text is not included.
    """
    round_bits = ", ".join(
        f"{rnd or 'unknown'} {n}" for rnd, n in sorted(by_round.items())
    ) or "none"
    names_bit = (
        f"{n_names} facilitator name(s) on the parameters row"
        if n_names
        else "0 facilitator names on the parameters row (Speaker N / S2 / Facilitator only)"
    )
    lines = [
        f"**{n_labelled} labelled workshop files** of {n_workshop} "
        f"workshop documents ({n_unlabelled} below the {min_share:.0%} "
        f"speaker-label share; {n_missing} missing on disk). "
        f"**{n_turns} speaker turns** ({round_bits}). {names_bit}. "
        "Jess Labels: Speaker N / S2 / facilitator names, tab or colon, "
        "mid-paragraph split. No turn text in this summary. "
        "10_sequence places 07 grounds on these turns.",
        "",
        "### Files (labelled or not)",
        "",
        "| file | round | labelled | turns | facilitator | participant |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for row in coverage:
        lines.append(
            "| {file} | {round} | {labelled} | {turns} | {facilitator} | {participant} |".format(
                file=row.get("file") or "",
                round=row.get("round") or "",
                labelled=row.get("labelled") or "",
                turns=row.get("turns") or 0,
                facilitator=row.get("facilitator") or 0,
                participant=row.get("participant") or 0,
            )
        )
    lines.extend(
        [
            "",
            "### Example turns (structure only)",
            "",
            "| file | turn_i | speaker | facilitator | words |",
            "| --- | ---: | --- | --- | ---: |",
        ]
    )
    if examples:
        for row in examples:
            lines.append(
                "| {file} | {turn_i} | {speaker} | {facilitator} | {words} |".format(
                    file=row.get("file") or "",
                    turn_i=row.get("turn_i"),
                    speaker=row.get("speaker") or "",
                    facilitator="yes" if row.get("facilitator") else "no",
                    words=row.get("words") or 0,
                )
            )
    else:
        lines.append("| — | — | — | — | — |")
    return "\n".join(lines)


def run_rebuild_speaker_turns(
    documents: Sequence[Mapping[str, Any]] | None = None,
    paragraphs_by_filename: Mapping[str, Sequence[str]] | None = None,
    *,
    facilitator_names: Sequence[str] | None = None,
    labelled_min_share: float = 0.5,
    treat_speaker_1_as_facilitator: bool = True,
    missing_hint: str | None = None,
    example_limit: int = 12,
    **_kwargs: object,
) -> tuple:
    """Access: labelled workshop speaker turns. Returns turns, markdown, n_turns.

    Markdown is coverage plus structure-only examples — no spoken text.
    """
    docs = [dict(row) for row in (documents or [])]
    paras_map = paragraphs_by_filename or {}
    names = list(facilitator_names or [])
    if isinstance(facilitator_names, str):
        names = [p.strip() for p in facilitator_names.split(",") if p.strip()]
    rules = Labels(names)
    min_share = float(labelled_min_share or 0.5)
    workshop = [
        row
        for row in docs
        if str(row.get("format") or row.get("group")) == "workshop"
    ]
    n_missing = 0
    n_unlabelled = 0
    n_labelled = 0
    by_round: dict[str, int] = {}
    turns: list[dict[str, Any]] = []
    coverage: list[dict[str, Any]] = []
    examples: list[dict[str, Any]] = []
    limit = max(0, int(example_limit or 0))
    for doc in workshop:
        rel = str(doc.get("filename") or "")
        rnd = str(doc.get("round") or "")
        paras = paras_map.get(rel)
        if paras is None:
            n_missing += 1
            coverage.append(
                {
                    "file": rel,
                    "round": rnd,
                    "labelled": "missing",
                    "turns": 0,
                    "facilitator": 0,
                    "participant": 0,
                }
            )
            continue
        if not is_labelled(paras, min_share=min_share, labels=rules):
            n_unlabelled += 1
            coverage.append(
                {
                    "file": rel,
                    "round": rnd,
                    "labelled": "no",
                    "turns": 0,
                    "facilitator": 0,
                    "participant": 0,
                }
            )
            continue
        n_labelled += 1
        recs = build_turns(
            paras,
            doc_id=rel,
            labels=rules,
            treat_speaker_1_as_facilitator=bool(
                treat_speaker_1_as_facilitator
            ),
        )
        for rec in recs:
            rec["round"] = rnd
            rec["format"] = "workshop"
            rec["filename"] = rel
        turns.extend(recs)
        by_round[rnd] = by_round.get(rnd, 0) + len(recs)
        n_fac = sum(1 for rec in recs if rec.get("facilitator"))
        coverage.append(
            {
                "file": rel,
                "round": rnd,
                "labelled": "yes",
                "turns": len(recs),
                "facilitator": n_fac,
                "participant": len(recs) - n_fac,
            }
        )
        if len(examples) < limit:
            for rec in recs:
                if len(examples) >= limit:
                    break
                examples.append(
                    {
                        "file": rel,
                        "turn_i": rec.get("turn_i"),
                        "speaker": rec.get("speaker") or "",
                        "facilitator": bool(rec.get("facilitator")),
                        "words": len(str(rec.get("text") or "").split()),
                    }
                )
    if not workshop:
        hint = missing_hint or (
            "No workshop rows in documents.yml. Run 01_chunk catalog first."
        )
        return [], hint, 0
    md = _turns_assess_markdown(
        n_workshop=len(workshop),
        n_labelled=n_labelled,
        n_unlabelled=n_unlabelled,
        n_missing=n_missing,
        min_share=min_share,
        n_turns=len(turns),
        by_round=by_round,
        n_names=len(names),
        coverage=coverage,
        examples=examples,
    )
    return _jsonable(turns), md, len(turns)

