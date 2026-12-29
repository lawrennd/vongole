"""Name soft topics with an LLM (CIP-0010).

Joins the pure helpers in ``topic_naming`` to a call. It is a separate module so
that the other grain functions, which use those helpers, do not depend on an LLM
client.
"""

from __future__ import annotations

import copy
import re
from typing import Any, Mapping, Optional, Sequence

from ..llm import CompleteFn, llm_complete
from .topic_naming import (
    _short_parent_for_placeholder,
    subject_grain_apply_focus_label,
    subject_grain_keys_needing_names,
    subject_grain_parse_label_reply,
    subject_grain_prepare_label,
    subject_grain_stub_label,
)

__all__ = [
    "relabel_proposed_split_plotly_spec",
    "subject_grain_name_focus_topic",
]

OFFLINE_MODELS = frozenset({"", "stub", "none", "offline", "fake"})

SYSTEM_PROMPT = (
    "You name soft consultation topics for human analysts. "
    'Reply with JSON only: {"label": "...", "description": "..."}.'
)

# What the reply parser returns when it finds no label and has no phrases.
_NO_LABEL = subject_grain_stub_label([], "topic")


def _clip_label(text: str, n: int = 28) -> str:
    """Shorten a label, keeping any ``→ (unnamed N)`` ending so siblings differ."""
    s = " ".join(str(text).split())
    if len(s) <= n:
        return s
    m = re.search(r"(→\s*\(unnamed\s+\d+\))\s*$", s, flags=re.IGNORECASE)
    if m:
        suffix = m.group(1)
        keep = n - len(suffix) - 1  # room for the ellipsis
        if keep >= 6:
            return s[:keep].rstrip() + "…" + suffix
    return s[: max(1, n - 1)] + "…"


def relabel_proposed_split_plotly_spec(
    spec: Any,
    *,
    child_labels: Sequence[str],
    parent_label: str | None = None,
) -> Any:
    """Return a copy of a proposed-split figure with its display names updated.

    Expects the traces in the order that the figure is built: phrases, parent
    ellipse, parent μ, then a dashed ellipse and a μ marker for each child.
    """
    if not isinstance(spec, dict) or not child_labels:
        return spec
    out = copy.deepcopy(spec)
    parent_name = parent_label or "parent"
    layout = out.get("layout")
    if isinstance(layout, dict):
        title = layout.get("title")
        old_text = title.get("text") if isinstance(title, dict) else title
        q = re.search(r"\(q=\d+\)", str(old_text or ""))
        text = f"Proposed split of «{_clip_label(parent_name, 40)}» — parent U_q" + (
            f" {q.group(0)}" if q else ""
        )
        if isinstance(title, dict):
            layout["title"] = {**title, "text": text}
        else:
            layout["title"] = {
                "text": text,
                "x": 0.0,
                "xanchor": "left",
                "font": {"size": 14, "color": "#0b0b0b"},
            }

    traces = out.get("data")
    if not isinstance(traces, list):
        return out
    child = -1
    for trace in traces:
        if not isinstance(trace, dict):
            continue
        name = str(trace.get("name") or "")
        mode = str(trace.get("mode") or "")
        line = trace.get("line")
        dash = line.get("dash") if isinstance(line, dict) else None
        if name.startswith("parent «"):
            trace["name"] = f"parent «{_clip_label(parent_name, 20)}»"
        elif name in {"parent μ", "phrases"}:
            continue
        elif dash == "dash" and mode == "lines":
            child += 1
            if child < len(child_labels):
                trace["name"] = _clip_label(child_labels[child])
        elif mode == "markers+text" and name.endswith(" μ"):
            if 0 <= child < len(child_labels):
                short = _clip_label(child_labels[child])
                trace["name"] = f"{short} μ"
                trace["text"] = [short]
    return out


def _name_one_topic(
    phrases: Any,
    responsibilities: Any,
    topic: str,
    label_prompt: Any,
    model: str,
    *,
    n_exemplars: int,
    temperature: float,
    complete: Optional[CompleteFn],
) -> tuple[str, str]:
    """Return ``(topic_key, label)`` for one topic."""
    prompt, exemplars, key = subject_grain_prepare_label(
        phrases,
        responsibilities,
        focus_topic=topic,
        label_prompt=label_prompt,
        n_exemplars=n_exemplars,
    )
    if model.lower() in OFFLINE_MODELS:
        return key, subject_grain_stub_label(exemplars, key)
    try:
        reply = llm_complete(
            prompt,
            model=model,
            temperature=temperature,
            system_prompt=SYSTEM_PROMPT,
            complete=complete,
        )
    except Exception as exc:
        raise RuntimeError(f"Naming failed for {key} (model={model}): {exc}") from exc
    # No phrases are passed, so that a missing label is seen, not made up. JSON
    # with no label in it comes back as its own first line.
    label = subject_grain_parse_label_reply(reply)
    if label == _NO_LABEL or label.startswith(("{", "[", "```")):
        raise ValueError(f"The reply for {key} (model={model}) has no usable name.")
    return key, label


def _relabel_pending(
    pending: Mapping[str, Any],
    labels: Mapping[str, str],
    uq_spec: Any,
    uq_by_topic: Any,
) -> tuple[Any, Any, Any]:
    """Put new names on the chart and record of a split awaiting confirmation."""
    children = [str(key) for key in pending.get("children") or []]
    if not children:
        return uq_spec, uq_by_topic, pending
    # The children replace the parent, so its key may now be one of theirs. Use
    # a live name only if the key is still its own; else the label it had.
    parent_key = pending.get("parent")
    parent = pending.get("parent_label") or "parent"
    if (
        parent_key is not None
        and str(parent_key) not in children
        and str(parent_key) in labels
    ):
        parent = labels[str(parent_key)]
    parent = str(_short_parent_for_placeholder(parent, parent_key))

    spec = uq_spec
    if not isinstance(spec, dict) and isinstance(uq_by_topic, dict):
        focus = str(pending.get("focus") or children[0])
        spec = uq_by_topic.get(focus) or uq_by_topic.get(children[0])
    if not isinstance(spec, dict):
        return uq_spec, uq_by_topic, pending

    spec = relabel_proposed_split_plotly_spec(
        spec,
        child_labels=[str(labels.get(key, key)) for key in children],
        parent_label=parent,
    )
    if isinstance(uq_by_topic, dict):
        uq_by_topic = {**uq_by_topic, **{key: spec for key in children}}
    renamed = {**pending, "parent_label": parent}
    if isinstance(renamed.get("history_entry"), dict):
        renamed["history_entry"] = {
            **renamed["history_entry"],
            "parent_label": parent,
        }
    return spec, uq_by_topic, renamed


def subject_grain_name_focus_topic(
    phrases: Any,
    responsibilities: Any,
    focus_topic: Any = "T0",
    topic_labels: Any = None,
    topic_parent: Any = None,
    topic_keys: Any = None,
    label_prompt: Any = None,
    label_model: Any = "stub",
    pending_proposal: Any = None,
    uq_spec: Any = None,
    uq_by_topic: Any = None,
    n_exemplars: int = 8,
    temperature: float = 0.2,
    complete: Optional[CompleteFn] = None,
) -> tuple:
    """Name every unnamed topic, or the focus topic if all have names.

    Makes one LLM call for each topic it names. ``label_model="stub"`` makes
    none, and uses the first words of a phrase. A failed call, or a reply with
    no usable name, raises an error; the inputs are never changed.

    Returns ``(topic_labels, topic_parent, topic_tree, uq_spec, uq_by_topic,
    pending_proposal)``. The last three only change while a split is awaiting
    confirmation.
    """
    model = str(label_model or "stub").strip()
    labels, parent, tree = topic_labels, topic_parent, None
    for topic in subject_grain_keys_needing_names(
        topic_labels, focus_topic, topic_keys
    ):
        key, label = _name_one_topic(
            phrases,
            responsibilities,
            topic,
            label_prompt,
            model,
            n_exemplars=int(n_exemplars),
            temperature=float(temperature),
            complete=complete,
        )
        labels, parent, tree = subject_grain_apply_focus_label(
            labels,
            key,
            label,
            topic_parent=parent,
            topic_keys=topic_keys,
            responsibilities=responsibilities,
        )
    if tree is None:
        focus = str(focus_topic)
        current = topic_labels if isinstance(topic_labels, dict) else {}
        labels, parent, tree = subject_grain_apply_focus_label(
            topic_labels,
            focus,
            current.get(focus, focus),
            topic_parent=topic_parent,
            topic_keys=topic_keys,
            responsibilities=responsibilities,
        )
    if isinstance(pending_proposal, dict) and pending_proposal:
        uq_spec, uq_by_topic, pending_proposal = _relabel_pending(
            pending_proposal, labels, uq_spec, uq_by_topic
        )
    return labels, parent, tree, uq_spec, uq_by_topic, pending_proposal
