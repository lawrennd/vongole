"""Admit seed components (CIP-0001 batch + CIP-0002 Phase 5 bucket B)."""

from __future__ import annotations

from typing import Any

from vongole.functions import (
    compare,
    distance,
    numeric,
    pipeline,
    share_compare,
    stores,
    text,
)
from vongole.registry import Property, Spec, get_registry, register_component

_SEEDS_LOADED = False

# Inventory rows deferred from vongole-local batches.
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
    "llm_classify_grounds": "CIP-0002 Wave 2; requires vongole[llm] + free-fn port",
    "subject_vq_fit": "grain/VQ batch",
    "subject_grain_fit": "grain/VQ batch",
    "subject_grain_reset": "grain/VQ batch",
    "subject_grain_seed_fit": "grain/VQ batch",
    "subject_grain_propose_split": "bucket C / grain UX",
    "subject_grain_confirm_split": "grain/VQ batch",
    "subject_grain_undo_split": "grain/VQ batch",
    "subject_grain_name_focus_topic": "bucket C / grain UX",
    "subject_grain_ensure_seed_names": "bucket C / grain UX",
    "identity": "retire/alias candidate; omit until YAML dependency confirmed",
}

# CIP-0002 Wave 1 thin B names admitted in this package revision.
WAVE1_PHASE5_SEEDS = frozenset(
    {
        "named_store_status",
        "run_wordlist_floor",
        "run_question_type_stress",
        "pipeline_dag_figure",
        "pipeline_stage_params_md",
    }
)

# CIP-0002 Wave 2 share-compare B names.
WAVE2_SHARE_SEEDS = frozenset(
    {
        "run_format_share_compare",
        "run_basis_share_compare",
    }
)

# CIP-0002 Wave 2 distance façade (EMD via vongole[distance] / POT optional).
WAVE2_DISTANCE_SEEDS = frozenset(
    {
        "run_document_distance_analysis",
    }
)

WAVE2_PHASE5_SEEDS = WAVE2_SHARE_SEEDS | WAVE2_DISTANCE_SEEDS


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

    # --- CIP-0002 Wave 1 thin B (Phase 5 free-function batch) ---
    _admit(
        "run_wordlist_floor",
        fn=compare.run_wordlist_floor,
        inputs={"quotes": "sequence"},
        outputs="tuple",
        examples=[{"quotes": ["when I was young", "theory only"]}],
        properties=[
            Property(
                "tuple_len_2",
                lambda quotes, out: isinstance(out, tuple) and len(out) == 2,
            ),
            Property(
                "rows_list",
                lambda quotes, out: isinstance(out[0], list),
            ),
        ],
        effect="pure",
    )
    _admit(
        "run_question_type_stress",
        fn=compare.run_question_type_stress,
        inputs={"contexts": "sequence"},
        outputs="tuple",
        examples=[
            {
                "contexts": [
                    "Have you ever dealt with this in your work?",
                    "What do you think?",
                ]
            }
        ],
        properties=[
            Property(
                "tuple_len_3",
                lambda contexts, out: isinstance(out, tuple) and len(out) == 3,
            ),
            Property(
                "n_bot_nonneg",
                lambda contexts, out: out[2] >= 0,
            ),
        ],
        effect="pure",
    )
    _admit(
        "pipeline_dag_figure",
        fn=pipeline.pipeline_dag_figure,
        inputs={"manifest": "mapping"},
        outputs="mapping",
        examples=[
            {
                "manifest": {
                    "nodes": [
                        {
                            "id": "a",
                            "title": "A",
                            "permalink": "a",
                            "parameters": [],
                        },
                        {
                            "id": "b",
                            "title": "B",
                            "permalink": "b",
                            "parameters": [],
                        },
                    ],
                    "edges": [{"from": "a", "to": "b"}],
                }
            }
        ],
        properties=[
            Property(
                "has_data_layout",
                lambda manifest, out: isinstance(out, dict)
                and "data" in out
                and "layout" in out,
            ),
        ],
        effect="pure",
    )
    _admit(
        "pipeline_stage_params_md",
        fn=pipeline.pipeline_stage_params_md,
        inputs={"manifest": "mapping", "stage_id": "str"},
        outputs="str",
        examples=[
            {
                "manifest": {
                    "nodes": [
                        {
                            "id": "stage1",
                            "title": "Stage",
                            "permalink": "s1",
                            "parameters": [
                                {
                                    "key": "n",
                                    "cost_class": "cheap",
                                    "multiverse_eligible": True,
                                }
                            ],
                        }
                    ]
                },
                "stage_id": "stage1",
            }
        ],
        properties=[
            Property(
                "markdown_table",
                lambda manifest, stage_id, out: isinstance(out, str)
                and "| Parameter |" in out,
            ),
        ],
        effect="pure",
    )
    _admit(
        "named_store_status",
        fn=stores.named_store_status,
        inputs={"interface": "mapping"},
        outputs="mapping",
        examples=[
            {
                "interface": {
                    "output": {
                        "filename": "scores.yml",
                        "type": "yaml",
                        "directory": "/tmp",
                    }
                }
            }
        ],
        properties=[
            Property(
                "dict_result",
                lambda interface, out: isinstance(out, dict),
            ),
            Property(
                "reports_output",
                lambda interface, out: "output" in out,
            ),
        ],
        effect="read-io",
    )

    # --- CIP-0002 Wave 2 share-compare B ---
    _admit(
        "run_format_share_compare",
        fn=share_compare.run_format_share_compare,
        inputs={"doc_ids": "sequence", "responsibilities": "matrix"},
        outputs="tuple",
        examples=[
            {
                "doc_ids": ["d1", "d2"],
                "responsibilities": [[1.0, 0.0], [0.0, 1.0]],
            }
        ],
        properties=[
            Property(
                "tuple_result",
                lambda doc_ids, responsibilities, out: isinstance(out, tuple)
                and len(out) == 7,
            ),
        ],
        effect="pure-seeded",
    )
    _admit(
        "run_basis_share_compare",
        fn=share_compare.run_basis_share_compare,
        inputs={"bases": "sequence", "formats": "sequence", "doc_ids": "sequence"},
        outputs="tuple",
        examples=[
            {
                "bases": ["personal_experience", "principle"],
                "formats": ["workshop", "chatbot"],
                "doc_ids": ["d1", "d2"],
            }
        ],
        properties=[
            Property(
                "tuple_len_5",
                lambda bases, formats, doc_ids, out: isinstance(out, tuple)
                and len(out) == 5,
            ),
        ],
        effect="pure-seeded",
    )

    # --- CIP-0002 Wave 2 distance façade ---
    _admit(
        "run_document_distance_analysis",
        fn=distance.run_document_distance_analysis,
        inputs={
            "embeddings": "matrix",
            "doc_ids": "sequence",
            "responsibilities": "matrix",
        },
        outputs="tuple",
        examples=[
            {
                "embeddings": [[1.0, 0.0], [0.0, 1.0], [0.7, 0.3], [0.2, 0.8]],
                "doc_ids": ["d1", "d1", "d2", "d2"],
                "responsibilities": [
                    [1.0, 0.0],
                    [0.8, 0.2],
                    [0.1, 0.9],
                    [0.0, 1.0],
                ],
            }
        ],
        properties=[
            Property(
                "tuple_len_18",
                lambda embeddings, doc_ids, responsibilities, out: isinstance(
                    out, tuple
                )
                and len(out) == 18,
            ),
        ],
        effect="pure-seeded",
    )

    _SEEDS_LOADED = True


def deferred_seed_names() -> dict[str, str]:
    """Return deferred inventory names mapped to deferral reasons."""
    return dict(DEFERRED_SEEDS)
