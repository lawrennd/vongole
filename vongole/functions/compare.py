"""Thin compare helpers admitted from referia (CIP-0002 Wave 1 / Wave 2).

Free functions only — no Compute binding. Study-specific wrappers stay in referia.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

__all__ = [
    "EXPERIENCE_BASES",
    "EXPERIENCE_WORDS",
    "QUESTION_TYPES",
    "run_question_type_stress",
    "run_wordlist_floor",
]

QUESTION_TYPES = {
    "asks about own / others' experience": (
        r"(?i)your own experience|experience of|have you (?:ever|had|used|"
        r"come across|dealt with|seen)|happened to you|affected you|"
        r"in your (?:work|job|life|family|area)|personally|someone you know|"
        r"anyone you know"
    ),
    "asks for an example": r"(?i)\bexample|for instance|a time when",
    "asks why / for reasons": r"(?i)\bwhy\b|what makes you|reason",
    "asks about conditions / safeguards": (
        r"(?i)red line|condition|safeguard|what would need|need to be in place|"
        r"in place|reassur"
    ),
    "asks how others might feel": (
        r"(?i)other people|others (?:in|might|would)|community|"
        r"residents (?:might|would|feel)"
    ),
    "asks about hopes / benefits": r"(?i)\bhope|benefit|opportunit|positive",
    "asks about concerns / risks": r"(?i)concern|worr|risk|negative",
}

EXPERIENCE_BASES = {"personal_experience", "others_experience"}

EXPERIENCE_WORDS = (
    r"(?i)\b(?:when i\b|i was\b|i had\b|i've had|i have had|i used to|"
    r"i went|i rang|i phoned|i called|i got\b|i've been|i've seen|i've used|"
    r"i've noticed|i've got|i have to\b|happened to (?:me|us)|"
    r"my (?:mum|mother|dad|father|son|daughter|husband|wife|partner|friend|"
    r"neighbou?r|family|kids|children|gran|nan|grandad|grandmother|"
    r"disability|condition|carer|job|work|manager|colleague)|"
    r"in my (?:job|work|experience|area|street|road)|at work|where i work|"
    r"i work (?:in|for|as|at)|we had|we were|"
    r"our (?:street|road|area|estate|bins))"
)


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    return value


def _md_table(rows: list[dict], columns: list[tuple[str, str]]) -> str:
    head = "| " + " | ".join(title for title, _ in columns) + " |"
    sep = "| " + " | ".join("---" for _ in columns) + " |"
    body = []
    for row in rows:
        cells = []
        for _, key in columns:
            val = row.get(key, "")
            if isinstance(val, float):
                cells.append(f"{val:.1f}")
            else:
                cells.append(str(val))
        body.append("| " + " | ".join(cells) + " |")
    return "\n".join([head, sep, *body])


def run_question_type_stress(
    contexts: Sequence[object] | None,
    formats: Iterable[object] | None = None,
    bases: Iterable[object] | None = None,
    unit_ids: Iterable[object] | None = None,
    *,
    patterns: Mapping[str, str] | None = None,
    **_kwargs: object,
) -> tuple:
    """Share of chatbot questions matching each pattern; experience after it.

    ``contexts`` / ``formats`` are per-unit. ``bases`` / ``unit_ids`` are
    per-phrase when present (from exploded grounds).
    """
    pats = dict(patterns or QUESTION_TYPES)
    ctx = list(contexts or [])
    fmts = list(formats) if formats is not None else ["chatbot"] * len(ctx)
    n_bot = 0
    asked = {name: 0 for name in pats}
    for text, fmt in zip(ctx, fmts):
        if str(fmt) != "chatbot":
            continue
        n_bot += 1
        blob = str(text or "")
        for name, pat in pats.items():
            if re.search(pat, blob):
                asked[name] += 1
    rows = []
    for name, count in asked.items():
        pct = (100.0 * count / n_bot) if n_bot else 0.0
        rows.append(
            {
                "bot_question": name,
                "n_questions": count,
                "pct_of_chatbot_units": round(pct, 1),
            }
        )

    md = _md_table(
        rows,
        [
            ("Bot question", "bot_question"),
            ("n", "n_questions"),
            ("% of chatbot units", "pct_of_chatbot_units"),
        ],
    )
    if n_bot:
        md = (
            f"{n_bot} chatbot units. Experience-question share is the paper's "
            f"0.3% stress-test denominator when the pattern is "
            f"`asks about own / others' experience`.\n\n"
            + md
        )
    else:
        md = "No chatbot units in `formats`.\n\n" + md
    return _jsonable(rows), md, n_bot


def run_wordlist_floor(
    quotes: Sequence[object] | None,
    bases: Iterable[object] | None = None,
    groups: Iterable[object] | None = None,
    doc_ids: Iterable[object] | None = None,
    *,
    pattern: str | None = None,
    **_kwargs: object,
) -> tuple:
    """Word-list experience floor on each point's own quote (no model)."""
    pat = re.compile(pattern or EXPERIENCE_WORDS)
    quotes = list(quotes or [])
    n = len(quotes)
    flags = [bool(pat.search(str(q or ""))) for q in quotes]
    n_hit = int(sum(flags))
    rows = [
        {
            "measure": "word list on own quote",
            "n_points": n,
            "n_hit": n_hit,
            "pct": round(100.0 * n_hit / n, 1) if n else 0.0,
        }
    ]
    if bases is not None:
        exp = [str(b) in EXPERIENCE_BASES for b in list(bases)]
        if len(exp) == n and n:
            rows.append(
                {
                    "measure": "LLM grounds (personal + others)",
                    "n_points": n,
                    "n_hit": int(sum(exp)),
                    "pct": round(100.0 * sum(exp) / n, 1),
                }
            )
    if groups is not None and doc_ids is not None and n:
        by = defaultdict(lambda: [0, 0])
        for hit, grp in zip(flags, groups):
            g = str(grp)
            by[g][1] += 1
            by[g][0] += int(hit)
        for g, (hit, tot) in sorted(by.items()):
            rows.append(
                {
                    "measure": f"word list · {g}",
                    "n_points": tot,
                    "n_hit": hit,
                    "pct": round(100.0 * hit / tot, 1) if tot else 0.0,
                }
            )
    md = _md_table(
        rows,
        [
            ("Measure", "measure"),
            ("n", "n_points"),
            ("hits", "n_hit"),
            ("% ", "pct"),
        ],
    )
    md = (
        "Word-list floor is a transparent lower bound: it misses much real "
        "experience. The **ratio** of workshop to chatbot hits is what the "
        "paper uses, not the absolute level. Own-words recode (format-blind "
        "LLM) waits on a later coding pass; it is not this table.\n\n"
        + md
    )
    return _jsonable(rows), md
