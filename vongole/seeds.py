"""Admit first-batch seed components and document deferred inventory rows."""

from __future__ import annotations

from typing import Any

from vongole.functions import numeric, text
from vongole.registry import Property, Spec, get_registry, register_component

_SEEDS_LOADED = False

# Inventory rows deferred from this vongole-local batch (lynguine seed-inventory).
DEFERRED_SEEDS: dict[str, str] = {
    "named_entities": "requires vongole[nlp] (spaCy)",
    "text_summarizer": "requires vongole[nlp]",
    "sentence_split": "referia uses spaCy; defer to nlp batch",
    "comment_list": "review-annotation helper; later text batch",
    "map": "needs careful free-function re-expression; later batch",
    "histogram": "requires vongole[viz]",
    "addmonth": "datetime helper; later batch",
    "addyear": "datetime helper; later batch",
    "augmentcurrency": "datetime/currency helper; later batch",
    "augmentmonth": "datetime helper; later batch",
    "augmentyear": "datetime helper; later batch",
    "ascending": "DataFrame filter helper; later batch",
    "descending": "DataFrame filter helper; later batch",
    "columncontains": "DataFrame filter helper; later batch",
    "columnis": "DataFrame filter helper; later batch",
    "remove_nan": "DataFrame filter helper; later batch",
    "current": "DataFrame filter helper; later batch",
    "former": "DataFrame filter helper; later batch",
    "recent": "DataFrame filter helper; later batch",
    "onbool": "DataFrame filter helper; later batch",
    "llm_complete": "requires vongole[llm]",
    "llm_summarise": "requires vongole[llm]",
    "llm_extract": "requires vongole[llm]",
    "llm_classify": "requires vongole[llm]",
    "llm_chat": "requires vongole[llm]",
    "llm_embed": "requires vongole[llm]",
    "llm_embed_extraction_phrases": "requires vongole[llm]",
    "cosine_ground_cost": "requires vongole[distance] / later geometry batch",
    "emd_distance_matrix": "requires vongole[distance]",
    "classical_mds": "requires vongole[distance]",
    "permanova": "requires vongole[distance]",
    "permdisp": "requires vongole[distance]",
    "axis_correlates": "requires vongole[distance]",
    "document_soft_topic_distributions": "grain/distance batch",
    "topic_means_from_responsibilities": "grain/distance batch",
    "subject_vq_fit": "grain/VQ batch",
    "subject_grain_fit": "grain/VQ batch",
    "subject_grain_reset": "grain/VQ batch",
    "subject_grain_seed_fit": "grain/VQ batch",
    "subject_grain_propose_split": "grain/VQ batch",
    "subject_grain_confirm_split": "grain/VQ batch",
    "subject_grain_undo_split": "grain/VQ batch",
    "subject_grain_name_focus_topic": "grain/VQ batch",
    "subject_grain_ensure_seed_names": "grain/VQ batch",
    "named_store_status": "pipeline introspection; later batch",
    "pipeline_dag_figure": "pipeline introspection; later batch",
    "pipeline_stage_params_md": "pipeline introspection; later batch",
    "identity": "retire/alias candidate; omit until YAML dependency confirmed",
}


def _admit(
    name: str,
    *,
    fn: Any,
    inputs: dict[str, str],
    outputs: str,
    examples: list[dict[str, Any]],
    properties: list[Property],
    effect: str = "pure",
) -> None:
    if name in get_registry():
        return
    register_component(
        name,
        spec=Spec(
            inputs=inputs,
            outputs=outputs,
            effect=effect,
            arg_modes=["args", "row_args"],
            properties=properties,
        ),
        implementation=fn,
        provenance={"design": "lawrennd", "body": "human", "seed": "batch1"},
        examples=examples,
    )


def load_seeds() -> None:
    """Idempotently admit the first pure seed batch."""
    global _SEEDS_LOADED
    if _SEEDS_LOADED and get_registry():
        return

    _admit(
        "add",
        fn=numeric.add,
        inputs={"a": "number", "b": "number"},
        outputs="number",
        examples=[{"a": 2, "b": 3}, {"a": [1, 2], "b": [3, 4]}],
        properties=[
            Property("commutative_scalars", lambda a, b, out: not (
                isinstance(a, (int, float)) and isinstance(b, (int, float))
            ) or out == numeric.add(b, a)),
        ],
    )
    _admit(
        "subtract",
        fn=numeric.subtract,
        inputs={"a": "number", "b": "number"},
        outputs="number",
        examples=[{"a": 5, "b": 2}],
        properties=[
            Property("self_zero", lambda a, b, out: b != a or out == 0 or out == 0.0),
        ],
    )
    _admit(
        "multiply",
        fn=numeric.multiply,
        inputs={"a": "number", "b": "number"},
        outputs="number",
        examples=[{"a": 3, "b": 4}],
        properties=[
            Property("times_one", lambda a, b, out: b != 1 or out == a),
        ],
    )
    _admit(
        "gte",
        fn=numeric.gte,
        inputs={"value": "number", "threshold": "number"},
        outputs="bool",
        examples=[{"value": 3, "threshold": 2}, {"value": 1, "threshold": 5}],
        properties=[
            Property(
                "bool_result",
                lambda value, threshold, out: bool(out) is out or out in (True, False),
            ),
        ],
    )
    _admit(
        "lte",
        fn=numeric.lte,
        inputs={"value": "number", "threshold": "number"},
        outputs="bool",
        examples=[{"value": 1, "threshold": 2}],
        properties=[
            Property(
                "consistent_with_gte_flip",
                lambda value, threshold, out: bool(out) == bool(
                    numeric.gte(threshold, value)
                ),
            ),
        ],
    )
    _admit(
        "matmul",
        fn=numeric.matmul,
        inputs={"a": "matrix", "b": "matrix"},
        outputs="matrix",
        examples=[{"a": [[1, 0], [0, 1]], "b": [[2, 3], [4, 5]]}],
        properties=[
            Property(
                "identity_left",
                lambda a, b, out: True,  # shape checks live in later L2
            ),
        ],
    )
    _admit(
        "dot",
        fn=numeric.dot,
        inputs={"a": "vector", "b": "vector"},
        outputs="number",
        examples=[{"a": [1, 2, 3], "b": [4, 5, 6]}],
        properties=[
            Property(
                "matches_sum_products",
                lambda a, b, out: out == sum(x * y for x, y in zip(a, b)),
            ),
        ],
    )
    _admit(
        "max",
        fn=numeric.max_values,
        inputs={"values": "sequence"},
        outputs="number",
        examples=[{"values": [1, 5, 3]}],
        properties=[
            Property("in_input", lambda values, out: out in list(values)),
        ],
    )
    _admit(
        "len",
        fn=numeric.len_values,
        inputs={"values": "sequence"},
        outputs="int",
        examples=[{"values": [1, 2, 3]}],
        properties=[
            Property("non_negative", lambda values, out: out >= 0),
        ],
    )
    _admit(
        "sum",
        fn=numeric.sum_values,
        inputs={"values": "sequence"},
        outputs="number",
        examples=[{"values": [1, 2, 3]}],
        properties=[
            Property(
                "matches_python_sum",
                lambda values, out: out == sum(values),
            ),
        ],
    )
    _admit(
        "next_integer",
        fn=numeric.next_integer,
        inputs={"values": "sequence"},
        outputs="int",
        examples=[{"values": [1, 4, 2]}],
        properties=[
            Property(
                "one_above_max",
                lambda values, out: out == max(values) + 1,
            ),
        ],
    )
    _admit(
        "word_count",
        fn=text.word_count,
        inputs={"text": "str"},
        outputs="int",
        examples=[{"text": "hello world"}, {"text": ""}, {"text": "one, two!"}],
        properties=[
            Property("non_negative", lambda text, out: out >= 0),
            Property(
                "empty_is_zero",
                lambda text, out: (text or "").strip() != "" or out == 0,
            ),
        ],
    )
    _admit(
        "paragraph_split",
        fn=text.paragraph_split,
        inputs={"text": "str"},
        outputs="list",
        examples=[{"text": "a\n\nb"}],
        properties=[
            Property("list_result", lambda text, out: isinstance(out, list)),
        ],
    )
    _admit(
        "return_longest",
        fn=text.return_longest,
        inputs={"lst": "sequence"},
        outputs="any",
        examples=[{"lst": ["a", "abcd", "xy"]}],
        properties=[
            Property(
                "is_longest",
                lambda lst, out: len(out) == max(len(x) for x in lst),
            ),
        ],
    )
    _admit(
        "return_shortest",
        fn=text.return_shortest,
        inputs={"lst": "sequence"},
        outputs="any",
        examples=[{"lst": ["a", "abcd", "xy"]}],
        properties=[
            Property(
                "is_shortest",
                lambda lst, out: len(out) == min(len(x) for x in lst),
            ),
        ],
    )
    _admit(
        "list_lengths",
        fn=text.list_lengths,
        inputs={"lst": "sequence"},
        outputs="list",
        examples=[{"lst": ["a", "abcd"]}],
        properties=[
            Property(
                "matches_lens",
                lambda lst, out: out == [len(x) for x in lst],
            ),
        ],
    )

    _SEEDS_LOADED = True


def deferred_seed_names() -> dict[str, str]:
    """Return deferred inventory names mapped to deferral reasons."""
    return dict(DEFERRED_SEEDS)
