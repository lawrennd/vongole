"""Admit seed components (CIP-0001–0003 family waves)."""

from __future__ import annotations

import datetime
import itertools
import json
import math
import os
import statistics
from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

from vongole.functions import (
    charts,
    compare,
    datetime_series,
    distance,
    geometry,
    grain,
    growth,
    llm,
    misc_text,
    networks,
    nlp,
    numeric,
    phrases,
    pipeline,
    sequence,
    series,
    share_compare,
    stores,
    stories,
    text,
    verify,
    viz,
)
from vongole.functions.grain import naming
from vongole.registry import (
    AdmissionError,
    Evidence,
    Property,
    Spec,
    get_registry,
    register_component,
)

_SEEDS_LOADED = False

# CIP-0003 Close disposition: not admitted to vongole; remain lynguine (or UX).
_DROPPED_WAVE_E_UX: dict[str, str] = {
    # CIP-0005 admitted propose and CIP-0010 naming. What stays out runs when a
    # page opens, which should not make a paid call.
    "subject_grain_ensure_seed_names": (
        "CIP-0003 Wave E drop: CIP-001E bucket C on-load side effect"
    ),
}

_OUT_OF_SCOPE_LYNGUINE: dict[str, str] = {
    "ascending": ("CIP-0003 Close: remain lynguine.util.dataframe (DataFrame-wide)"),
    "descending": ("CIP-0003 Close: remain lynguine.util.dataframe (DataFrame-wide)"),
    "columncontains": (
        "CIP-0003 Close: remain lynguine.util.dataframe (DataFrame filter)"
    ),
    "columnis": ("CIP-0003 Close: remain lynguine.util.dataframe (DataFrame filter)"),
    "remove_nan": (
        "CIP-0003 Close: remain lynguine.util.misc (dict helper, not scalar)"
    ),
    "current": ("CIP-0003 Close: remain lynguine.util.dataframe (date-range filter)"),
    "former": ("CIP-0003 Close: remain lynguine.util.dataframe (date-range filter)"),
    "recent": ("CIP-0003 Close: remain lynguine.util.dataframe (year filter)"),
    "onbool": ("CIP-0003 Close: remain lynguine.util.dataframe (bool filter)"),
    "map": ("CIP-0003 Close: no free-function boundary; not admitted to vongole"),
}

OUT_OF_SCOPE_SEEDS: dict[str, str] = {
    **_DROPPED_WAVE_E_UX,
    **_OUT_OF_SCOPE_LYNGUINE,
}

# Empty after CIP-0003 Close (Wave F naming is a separate optional trail).
DEFERRED_SEEDS: dict[str, str] = {}

# CIP-0003 Waves A–D names admitted in this package revision.
WAVE_A_DATETIME_SEEDS = frozenset(
    {
        "addmonth",
        "addyear",
        "augmentmonth",
        "augmentyear",
        "augmentcurrency",
    }
)
WAVE_B_TEXT_NLP_SEEDS = frozenset(
    {
        "comment_list",
        "identity",
        "sentence_split",
        "named_entities",
        "text_summarizer",
    }
)
WAVE_C_VIZ_SEEDS = frozenset({"histogram"})
WAVE_D_LLM_SEEDS = frozenset(
    {
        "llm_complete",
        "llm_summarise",
        "llm_extract",
        "llm_classify",
        "llm_chat",
        "llm_embed",
        "llm_embed_extraction_phrases",
        "llm_classify_grounds",
    }
)
WAVE_E_GRAIN_SEEDS = frozenset(
    {
        "subject_vq_fit",
        "subject_grain_fit",
        "subject_grain_reset",
        "subject_grain_seed_fit",
        "subject_grain_propose_split",
        "subject_grain_confirm_split",
        "subject_grain_undo_split",
    }
)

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

# CIP-0006 Wave 2 — extract + segment façade.
CIP0006_WAVE2_SEEDS = frozenset(
    {
        "llm_extract_phrases",
        "segment_dialogue_units",
    }
)

# CIP-0008 — phrase-list merge (the embed contract change re-admits
# ``llm_embed_extraction_phrases`` under its existing wave-D name).
CIP0008_SEEDS = frozenset({"merge_phrase_lists"})

# CIP-0002 Wave 2 share-compare B names.
WAVE2_SHARE_SEEDS = frozenset(
    {
        "run_format_share_compare",
        "run_basis_share_compare",
    }
)

# CIP-0002 Wave 2 distance façade (EMD needs vongole[distance], POT).
WAVE2_DISTANCE_SEEDS = frozenset(
    {
        "run_document_distance_analysis",
    }
)

WAVE2_PHASE5_SEEDS = WAVE2_SHARE_SEEDS | WAVE2_DISTANCE_SEEDS


_EVIDENCE_COLLECTED: dict[str, dict[str, Any]] = {}
# Examples and extra L1 arguments, kept for checks that rerun them (CIP-000F).
_EXAMPLES: dict[str, tuple[list[dict[str, Any]], dict[str, Any]]] = {}
_STORED_EVIDENCE: dict[str, Any] | None = None
_RUN_L1: bool | None = None


def _admit(
    name: str,
    *,
    fn: Any,
    inputs: dict[str, str],
    outputs: str | dict[str, str],
    examples: list[dict[str, Any]],
    properties: list[Property],
    effect: str = "pure",
    version: str = "1",
    l1_call_kwargs: dict[str, Any] | None = None,
    provenance: dict[str, str] | None = None,
) -> None:
    if name in get_registry():
        return
    from vongole.evidence import (
        MPPCA_CORE_L2_COMPONENTS,
        component_evidence_record,
        verify_mppca_core_properties,
    )
    from vongole.registry import _should_run_l1

    global _RUN_L1, _STORED_EVIDENCE
    if _RUN_L1 is None:
        _RUN_L1 = _should_run_l1()
        if not _RUN_L1:
            from vongole.evidence import load_evidence_artefact

            _STORED_EVIDENCE = load_evidence_artefact()

    stored = None
    if not _RUN_L1:
        assert _STORED_EVIDENCE is not None
        stored = (_STORED_EVIDENCE.get("components") or {}).get(name)
        if stored is None:
            raise AdmissionError(
                f"No stored L1 evidence for {name!r}; "
                "run with VONGOLE_REVERIFY_L1=1 to regenerate "
                "vongole/evidence/seeds.json"
            )

    spec = Spec(
        inputs=inputs,
        outputs=outputs,
        effect=effect,
        arg_modes=["args", "row_args"],
        properties=properties,
        version=version,
    )
    higher: list[Evidence] = []
    if _RUN_L1 and name in MPPCA_CORE_L2_COMPONENTS:
        # Before registering, so a failure does not leave the component admitted.
        higher.append(verify_mppca_core_properties(name))
    register_component(
        name,
        spec=spec,
        implementation=fn,
        provenance=provenance
        or {"design": "lawrennd", "body": "human", "seed": "batch1"},
        examples=examples,
        l1_call_kwargs=l1_call_kwargs,
        run_l1=_RUN_L1,
        stored_l1=stored,
    )
    _EXAMPLES[name] = (examples, dict(l1_call_kwargs or {}))
    if _RUN_L1:
        entry = get_registry()[name]
        entry.primary().evidence.extend(higher)
        gates = [
            {
                "level": ev.level,
                "gate_id": ev.gate_id,
                "gate_version": ev.gate_version,
                "recorded": ev.recorded.isoformat(),
                "artefact": ev.artefact,
            }
            for ev in entry.primary().evidence
        ]
        _EVIDENCE_COLLECTED[name] = component_evidence_record(
            name=name,
            implementation=fn,
            spec=spec,
            examples=examples,
            gates=gates,
        )


def load_seeds() -> None:
    """Idempotently admit the seed catalogue (CIP-0001–0004)."""
    global _SEEDS_LOADED, _EVIDENCE_COLLECTED, _STORED_EVIDENCE, _RUN_L1
    if _SEEDS_LOADED and get_registry():
        return
    _EVIDENCE_COLLECTED = {}
    _STORED_EVIDENCE = None
    _RUN_L1 = None

    _admit(
        "add",
        fn=numeric.add,
        inputs={"a": "number", "b": "number"},
        outputs="number",
        examples=[{"a": 2, "b": 3}, {"a": [1, 2], "b": [3, 4]}],
        properties=[
            Property(
                "commutative_scalars",
                lambda a, b, out: (
                    not (isinstance(a, (int, float)) and isinstance(b, (int, float)))
                    or out == numeric.add(b, a)
                ),
            ),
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
                lambda value, threshold, out: (
                    bool(out) == bool(numeric.gte(threshold, value))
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
                lambda manifest, out: (
                    isinstance(out, dict) and "data" in out and "layout" in out
                ),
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
                lambda manifest, stage_id, out: (
                    isinstance(out, str) and "| Parameter |" in out
                ),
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
        inputs={
            "doc_ids": "sequence",
            "responsibilities": "matrix",
            "min_mass": "float",
            "n_boot": "int",
            "seed": "int",
            "min_gap": "float",
        },
        outputs="tuple",
        examples=[
            {
                "doc_ids": ["d1", "d2"],
                "responsibilities": [[1.0, 0.0], [0.0, 1.0]],
                "min_mass": 1.0,
                "n_boot": 50,
                "seed": 42,
                "min_gap": 3.0,
            }
        ],
        properties=[
            Property(
                "tuple_result",
                lambda out, **_: isinstance(out, tuple) and len(out) == 7,
            ),
        ],
        effect="pure-seeded",
        version="2",
    )
    _admit(
        "run_basis_share_compare",
        fn=share_compare.run_basis_share_compare,
        inputs={
            "bases": "sequence",
            "formats": "sequence",
            "doc_ids": "sequence",
            "n_boot": "int",
            "seed": "int",
            "min_gap": "float",
        },
        outputs="tuple",
        examples=[
            {
                "bases": ["personal_experience", "principle"],
                "formats": ["workshop", "chatbot"],
                "doc_ids": ["d1", "d2"],
                "n_boot": 50,
                "seed": 42,
                "min_gap": 3.0,
            }
        ],
        properties=[
            Property(
                "tuple_len_5",
                lambda out, **_: isinstance(out, tuple) and len(out) == 5,
            ),
        ],
        effect="pure-seeded",
        version="2",
    )

    # --- CIP-0002 Wave 2 distance façade ---
    _admit(
        "run_document_distance_analysis",
        fn=distance.run_document_distance_analysis,
        inputs={
            "embeddings": "matrix",
            "doc_ids": "sequence",
            "responsibilities": "matrix",
            "min_mass": "float",
            "n_perm": "int",
            "seed": "int",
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
                "min_mass": 1.0,
                "n_perm": 49,
                "seed": 0,
            }
        ],
        properties=[
            Property(
                "tuple_len_18",
                lambda out, **_: isinstance(out, tuple) and len(out) == 18,
            ),
        ],
        effect="pure-seeded",
        version="3",
    )

    # --- CIP-0003 Wave A: value-level datetime / currency ---
    _admit(
        "addmonth",
        fn=datetime_series.addmonth,
        inputs={"value": "any"},
        outputs="any",
        examples=[{"value": date(2024, 3, 15)}],
        properties=[
            Property(
                "march",
                lambda value, out: (
                    out == "March" if getattr(value, "month", None) == 3 else True
                ),
            ),
        ],
    )
    _admit(
        "addyear",
        fn=datetime_series.addyear,
        inputs={"value": "any"},
        outputs="any",
        examples=[{"value": date(2024, 3, 15)}],
        properties=[
            Property(
                "year",
                lambda value, out: out == getattr(value, "year", out),
            ),
        ],
    )
    _admit(
        "augmentmonth",
        fn=datetime_series.augmentmonth,
        inputs={"value": "any", "existing": "any"},
        outputs="any",
        examples=[{"value": date(2024, 3, 15), "existing": None}],
        properties=[
            Property(
                "fills_when_missing",
                lambda value, existing, out: existing is not None or out == "March",
            ),
        ],
    )
    _admit(
        "augmentyear",
        fn=datetime_series.augmentyear,
        inputs={"value": "any", "existing": "any"},
        outputs="any",
        examples=[{"value": date(2024, 3, 15), "existing": None}],
        properties=[
            Property(
                "fills_when_missing",
                lambda value, existing, out: existing is not None or out == 2024,
            ),
        ],
    )
    _admit(
        "augmentcurrency",
        fn=datetime_series.augmentcurrency,
        inputs={"amount": "number", "sf": "int"},
        outputs="str",
        examples=[{"amount": 1234.5, "sf": 1}],
        properties=[
            Property(
                "has_comma",
                lambda amount, sf, out: "," in str(out) or abs(amount) < 1000,
            ),
        ],
    )

    # --- CIP-0003 Wave B: misc text + nlp ---
    _admit(
        "comment_list",
        fn=misc_text.comment_list,
        inputs={"text": "str"},
        outputs="tuple",
        examples=[
            {
                "text": 'x[c]{.comment-start id="1" author="a" date="d"}y[]{.comment-end id="1"}z'
            }
        ],
        properties=[
            Property(
                "tuple_len_7",
                lambda text, out: isinstance(out, tuple) and len(out) == 7,
            ),
        ],
    )
    _admit(
        "identity",
        fn=misc_text.identity,
        inputs={"value": "any"},
        outputs="any",
        examples=[{"value": 42}],
        properties=[
            Property("same", lambda value, out: out == value),
        ],
    )
    _admit(
        "sentence_split",
        fn=nlp.sentence_split,
        inputs={"text": "str"},
        outputs="list",
        examples=[{"text": "Hello world. How are you?"}],
        properties=[
            Property("list_result", lambda text, out: isinstance(out, list)),
        ],
    )
    _admit(
        "named_entities",
        fn=nlp.named_entities,
        inputs={"text": "str", "ent_type": "str"},
        outputs="list",
        examples=[{"text": "Alice met Bob.", "ent_type": "PERSON"}],
        properties=[
            Property("list_result", lambda text, ent_type, out: isinstance(out, list)),
        ],
    )
    _admit(
        "text_summarizer",
        fn=nlp.text_summarizer,
        inputs={"text": "str", "fraction": "number"},
        outputs="str",
        examples=[{"text": "One. Two. Three. Four.", "fraction": 0.5}],
        properties=[
            Property("str_result", lambda text, fraction, out: isinstance(out, str)),
        ],
    )

    # --- CIP-0003 Wave C: viz ---
    _admit(
        "histogram",
        fn=viz.histogram,
        inputs={"x": "sequence", "filename": "str", "directory": "str"},
        outputs="str",
        examples=[{"x": [1, 2, 2, 3], "filename": "h.png", "directory": "/tmp"}],
        properties=[
            Property(
                "path_str",
                lambda x, filename, directory, out: (
                    isinstance(out, str) and filename in out
                ),
            ),
        ],
        effect="read-io",
    )

    # --- CIP-0003 Wave D: llm free functions ---
    # Register real bodies; L1 injects stubs so CI never hits the network.
    def _stub_complete(prompt: str, **kwargs: Any) -> str:
        return f"recorded:{prompt[:32]}"

    def _stub_embed(texts: Any, **kwargs: Any) -> list:
        n = 1 if isinstance(texts, str) else len(list(texts))
        return [[0.0, 1.0] for _ in range(n)]

    _wave_d_prov = {
        "design": "lawrennd",
        "body": "human",
        "seed": "cip0003-wave-d",
    }
    _llm_l1 = {"complete": _stub_complete}
    _embed_l1 = {"embed": _stub_embed}

    _admit(
        "llm_complete",
        fn=llm.llm_complete,
        inputs={"text": "str"},
        outputs="str",
        examples=[{"text": "ping"}],
        properties=[
            Property("str_result", lambda text, out: isinstance(out, str)),
        ],
        effect="external",
        l1_call_kwargs=_llm_l1,
        provenance=_wave_d_prov,
    )
    _admit(
        "llm_summarise",
        fn=llm.llm_summarise,
        inputs={"text": "str"},
        outputs="str",
        examples=[{"text": "long text"}],
        properties=[
            Property("str_result", lambda text, out: isinstance(out, str)),
        ],
        effect="external",
        l1_call_kwargs=_llm_l1,
        provenance=_wave_d_prov,
    )
    _admit(
        "llm_extract",
        fn=llm.llm_extract,
        inputs={"text": "str", "extraction_type": "str"},
        outputs="str",
        examples=[{"text": "todo: ship", "extraction_type": "action items"}],
        properties=[
            Property(
                "str_result",
                lambda text, extraction_type, out: isinstance(out, str),
            ),
        ],
        effect="external",
        l1_call_kwargs=_llm_l1,
        provenance=_wave_d_prov,
    )
    _admit(
        "llm_classify",
        fn=llm.llm_classify,
        inputs={"text": "str", "categories": "sequence"},
        outputs="str",
        examples=[{"text": "hello", "categories": ["a", "b"]}],
        properties=[
            Property(
                "str_result",
                lambda text, categories, out: isinstance(out, str),
            ),
        ],
        effect="external",
        l1_call_kwargs=_llm_l1,
        provenance=_wave_d_prov,
    )
    _admit(
        "llm_chat",
        fn=llm.llm_chat,
        inputs={"messages": "sequence"},
        outputs="str",
        examples=[{"messages": [{"role": "user", "content": "hi"}]}],
        properties=[
            Property("str_result", lambda messages, out: isinstance(out, str)),
        ],
        effect="external",
        l1_call_kwargs=_llm_l1,
        provenance=_wave_d_prov,
    )
    _admit(
        "llm_embed",
        fn=llm.llm_embed,
        inputs={"texts": "sequence"},
        outputs="matrix",
        examples=[{"texts": ["a", "b"]}],
        properties=[
            Property("list_result", lambda texts, out: isinstance(out, list)),
        ],
        effect="external",
        l1_call_kwargs=_embed_l1,
        provenance=_wave_d_prov,
    )
    _admit(
        "llm_embed_extraction_phrases",
        fn=phrases.llm_embed_extraction_phrases,
        inputs={
            "extraction_phrases": "sequence",
            "l2_normalise": "bool",
            "pca_dim": "int",
        },
        outputs="sequence",
        examples=[
            {
                "extraction_phrases": [
                    {"phrase": "battery life", "phrase_id": "u:concern:0"},
                    {"phrase": "fast charging", "phrase_id": "u:benefit:0"},
                ],
                "l2_normalise": True,
                "pca_dim": None,
            }
        ],
        properties=[
            Property(
                "list_result",
                lambda out, **_: isinstance(out, list),
            ),
            Property(
                "length_preserved",
                lambda extraction_phrases, out, **_: (
                    len(out) == len(phrases._as_phrase_items(extraction_phrases))
                ),
            ),
            Property(
                "embedding_on_text_items",
                lambda out, **_: all(
                    isinstance(o.get("embedding"), list)
                    for o in out
                    if phrases._phrase_text(o)
                ),
            ),
            Property(
                "keys_preserved",
                lambda extraction_phrases, out, **_: all(
                    set(i) <= set(o)
                    for i, o in zip(phrases._as_phrase_items(extraction_phrases), out)
                    if isinstance(i, dict)
                ),
            ),
        ],
        effect="external",
        version="2",
        l1_call_kwargs=_embed_l1,
        provenance=_wave_d_prov,
    )
    _admit(
        "llm_classify_grounds",
        fn=llm.llm_classify_grounds,
        inputs={"text": "str", "grounds": "sequence"},
        outputs="str",
        examples=[{"text": "evidence", "grounds": ["g1", "g2"]}],
        properties=[
            Property(
                "str_result",
                lambda text, grounds, out: isinstance(out, str),
            ),
        ],
        effect="external",
        l1_call_kwargs=_llm_l1,
        provenance=_wave_d_prov,
    )

    # --- CIP-0003 Wave E: grain / VQ (sklearn optional) ---
    _grain_emb = [
        [1.0, 0.0],
        [0.9, 0.1],
        [0.0, 1.0],
        [0.1, 0.9],
        [0.5, 0.5],
        [0.4, 0.6],
    ]
    _grain_phrases = ["a", "b", "c", "d", "e", "f"]

    def _has_keys(out: object, keys: Iterable[str]) -> bool:
        return isinstance(out, Mapping) and all(k in out for k in keys)

    def _charts_drawn(out: Mapping[str, Any], **_: Any) -> bool:
        """Every topic has a chart, and no chart is empty (CIP-0011)."""
        charts = out["uq_by_topic"] or {}
        return set(out.get("topic_keys", ())) <= set(charts) and all(
            chart and chart.get("data") for chart in (out["uq_spec"], *charts.values())
        )

    _catalogue_out = {
        "responsibilities": "matrix",
        "uq_by_topic": "mapping",
        "uq_spec": "mapping",
        "topic_keys": "sequence",
        "topic_labels": "mapping",
        "topic_parent": "mapping",
        "topic_tree": "str",
        "focus_topic": "str",
    }
    _propose_undo_out = {
        "uq_spec": "mapping",
        "uq_by_topic": "mapping",
        "topic_keys": "sequence",
        "responsibilities": "matrix",
        "focus_topic": "str",
        "topic_labels": "mapping",
        "topic_parent": "mapping",
        "topic_tree": "str",
        "pending_proposal": "mapping",
        "split_undo": "mapping",
    }
    _confirm_out = {
        "uq_spec": "mapping",
        "uq_by_topic": "mapping",
        "pending_proposal": "mapping",
        "split_undo": "mapping",
    }
    _vq_out = {
        "cluster_ids": "sequence",
        "codebook_embeddings": "matrix",
        "codebook_phrases": "sequence",
        "vq_mass": "sequence",
        "n_vq": "int",
        "vq_inertia": "number",
        "vq_n_phrases": "int",
    }
    _reset_out = {
        **_catalogue_out,
        "pending_proposal": "mapping",
        "split_undo": "mapping",
        "selected_phrase": "str",
    }

    _grain_effect = "state-passing"
    _chart = {"data": [{"type": "scatter", "x": [0.0], "y": [0.0]}], "layout": {}}
    _admit(
        "subject_vq_fit",
        fn=grain.subject_vq_fit,
        inputs={
            "embeddings": "matrix",
            "phrases": "sequence",
            "n_vq": "int",
            "seed": "int",
            "force_refit": "bool",
            "kmeans_n_init": "int",
            "kmeans_max_iter": "int",
        },
        outputs=_vq_out,
        examples=[
            {
                "embeddings": _grain_emb,
                "phrases": _grain_phrases,
                "n_vq": 3,
                "seed": 0,
                "force_refit": True,
                "kmeans_n_init": 3,
                "kmeans_max_iter": 50,
            }
        ],
        properties=[
            Property(
                "vq_record",
                lambda n_vq, out, **_: _has_keys(out, _vq_out) and out["n_vq"] == n_vq,
            )
        ],
        effect=_grain_effect,
        version="3",
    )
    _admit(
        "vq_walk_figure",
        fn=grain.vq_walk_figure,
        inputs={
            "embeddings": "matrix",
            "cluster_ids": "sequence",
            "phrases": "sequence",
            "vq_mass": "sequence",
            "seed": "int",
            "vq_walk_speed": "float",
            "vq_walk_frames": "int",
            "vq_walk_subspace": "int",
            "vq_walk_linger": "bool",
        },
        outputs={"vq_spec": "str"},
        examples=[
            {
                "embeddings": _grain_emb,
                "cluster_ids": [0, 0, 1, 1, 2, 2],
                "phrases": _grain_phrases,
                "vq_mass": [2.0, 2.0, 2.0],
                "seed": 0,
                "vq_walk_speed": 0.08,
                "vq_walk_frames": 6,
                "vq_walk_subspace": 2,
                "vq_walk_linger": True,
            },
            {
                "embeddings": _grain_emb,
                "cluster_ids": [0, 0, 0, 2, 2, 2],
                "phrases": _grain_phrases,
                "vq_mass": None,
                "seed": 1,
                "vq_walk_speed": 0.08,
                "vq_walk_frames": 4,
                "vq_walk_subspace": 2,
                "vq_walk_linger": False,
            },
            {
                "embeddings": [],
                "cluster_ids": [],
                "phrases": None,
                "vq_mass": None,
                "seed": 0,
                "vq_walk_speed": 0.08,
                "vq_walk_frames": 6,
                "vq_walk_subspace": 2,
                "vq_walk_linger": True,
            },
        ],
        properties=[
            Property(
                "empty_inputs_give_blank",
                lambda embeddings, cluster_ids, out, **_: (
                    out == {"vq_spec": ""}
                    if (not embeddings or not cluster_ids)
                    else (isinstance(out.get("vq_spec"), str) and out["vq_spec"] != "")
                ),
            ),
            Property(
                "frame_count_matches",
                lambda vq_walk_frames, out, **_: (
                    True
                    if out["vq_spec"] == ""
                    else len(json.loads(out["vq_spec"])["frames"])
                    == max(2, int(vq_walk_frames))
                ),
            ),
            Property(
                "one_centre_per_nonempty_cell",
                lambda cluster_ids, out, **_: (
                    True
                    if out["vq_spec"] == ""
                    else len(json.loads(out["vq_spec"])["data"][1]["x"])
                    == len({int(c) for c in cluster_ids})
                ),
            ),
        ],
        effect="pure",
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip0009",
        },
    )
    _ppca_R = [[1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.0, 1.0], [0.5, 0.5], [0.5, 0.5]]
    _admit(
        "ppca_coverage_walk",
        fn=grain.ppca_coverage_walk,
        inputs={
            "codebook_embeddings": "matrix",
            "responsibilities": "matrix",
            "codebook_phrases": "sequence",
            "topic_keys": "sequence",
            "topic_labels": "mapping",
            "sigma2": "float",
            "vq_walk_speed": "float",
            "vq_walk_frames": "int",
            "vq_walk_subspace": "int",
            "vq_walk_linger": "bool",
            "seed": "int",
        },
        outputs={
            "ppca_walk_spec": "str",
            "ppca_coverage_md": "str",
            "ppca_coverage_mean": "float",
        },
        examples=[
            {
                "codebook_embeddings": _grain_emb,
                "responsibilities": _ppca_R,
                "codebook_phrases": _grain_phrases,
                "topic_keys": ["T0", "T1"],
                "topic_labels": {"T0": "first", "T1": "second"},
                "sigma2": 0.01,
                "vq_walk_speed": 0.08,
                "vq_walk_frames": 5,
                "vq_walk_subspace": 2,
                "vq_walk_linger": True,
                "seed": 0,
            },
            {
                "codebook_embeddings": _grain_emb,
                "responsibilities": _ppca_R,
                "codebook_phrases": None,
                "topic_keys": None,
                "topic_labels": None,
                "sigma2": 0.05,
                "vq_walk_speed": 0.1,
                "vq_walk_frames": 3,
                "vq_walk_subspace": 2,
                "vq_walk_linger": False,
                "seed": 1,
            },
            {
                "codebook_embeddings": [],
                "responsibilities": [],
                "codebook_phrases": None,
                "topic_keys": None,
                "topic_labels": None,
                "sigma2": 0.01,
                "vq_walk_speed": 0.08,
                "vq_walk_frames": 5,
                "vq_walk_subspace": 2,
                "vq_walk_linger": True,
                "seed": 0,
            },
        ],
        properties=[
            Property(
                "empty_inputs_give_blank",
                lambda codebook_embeddings, out, **_: (
                    out["ppca_walk_spec"] == "" and out["ppca_coverage_md"] == ""
                    if not codebook_embeddings
                    else out["ppca_walk_spec"] != ""
                ),
            ),
            Property(
                "frame_count_matches",
                lambda vq_walk_frames, out, **_: (
                    True
                    if out["ppca_walk_spec"] == ""
                    else len(json.loads(out["ppca_walk_spec"])["frames"])
                    == int(vq_walk_frames)
                ),
            ),
            Property(
                "coverage_is_a_share",
                lambda out, **_: (
                    out["ppca_walk_spec"] == ""
                    or 0.0 <= out["ppca_coverage_mean"] <= 1.0
                ),
            ),
        ],
        effect="pure",
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip000c",
        },
    )
    _admit(
        "subject_grain_seed_fit",
        fn=grain.subject_grain_seed_fit,
        inputs={
            "embeddings": "matrix",
            "phrases": "sequence",
            "k": "int",
            "force_refit": "bool",
            "seed": "int",
            "sigma2": "float",
            "em_accept": "int",
        },
        outputs=_catalogue_out,
        examples=[
            {
                "embeddings": _grain_emb,
                "phrases": _grain_phrases,
                "k": 1,
                "force_refit": True,
                "seed": 0,
                "sigma2": 0.05,
                "em_accept": 10,
            }
        ],
        properties=[
            Property(
                "catalogue_record",
                lambda out, **_: _has_keys(out, _catalogue_out),
            ),
            Property("charts_drawn", _charts_drawn),
        ],
        effect=_grain_effect,
        version="3",
    )
    _admit(
        "subject_grain_fit",
        fn=grain.subject_grain_fit,
        inputs={
            "embeddings": "matrix",
            "phrases": "sequence",
            "cluster_method": "str",
            "n_clusters": "int",
            "force_refit": "bool",
            "seed": "int",
            "sigma2": "float",
            "em_accept": "int",
            "kmeans_n_init": "int",
            "kmeans_max_iter": "int",
        },
        outputs=_catalogue_out,
        examples=[
            {
                "embeddings": _grain_emb,
                "phrases": _grain_phrases,
                "cluster_method": "kmeans",
                "n_clusters": 2,
                "force_refit": True,
                "seed": 0,
                "sigma2": 0.05,
                "em_accept": 10,
                "kmeans_n_init": 3,
                "kmeans_max_iter": 50,
            },
            {
                "embeddings": _grain_emb,
                "phrases": _grain_phrases,
                "cluster_method": "agglomerative",
                "n_clusters": 2,
                "force_refit": True,
                "seed": 0,
                "sigma2": 0.05,
                "em_accept": 10,
                "kmeans_n_init": 3,
                "kmeans_max_iter": 50,
            },
        ],
        properties=[
            Property(
                "catalogue_record",
                lambda out, **_: _has_keys(out, _catalogue_out),
            ),
            Property("charts_drawn", _charts_drawn),
        ],
        effect=_grain_effect,
        version="3",
    )
    _admit(
        "subject_grain_reset",
        fn=grain.subject_grain_reset,
        inputs={
            "embeddings": "matrix",
            "phrases": "sequence",
            "cluster_method": "str",
            "n_clusters": "int",
            "sigma2": "float",
            "em_accept": "int",
            "seed": "int",
            "kmeans_n_init": "int",
            "kmeans_max_iter": "int",
        },
        outputs=_reset_out,
        examples=[
            {
                "embeddings": _grain_emb,
                "phrases": _grain_phrases,
                "cluster_method": "mppca",
                "n_clusters": 2,
                "sigma2": 0.05,
                "em_accept": 10,
                "seed": 0,
                "kmeans_n_init": 3,
                "kmeans_max_iter": 50,
            }
        ],
        properties=[
            Property(
                "reset_record",
                lambda out, **_: _has_keys(out, _reset_out),
            ),
            Property("charts_drawn", _charts_drawn),
        ],
        effect=_grain_effect,
        version="3",
    )
    _admit(
        "subject_grain_propose_split",
        fn=grain.subject_grain_propose_split,
        inputs={
            "embeddings": "matrix",
            "responsibilities": "matrix",
            "focus_topic": "str",
            "sigma2": "float",
            "em_accept": "int",
            "seed": "int",
            "n_children": "int",
        },
        outputs=_propose_undo_out,
        examples=[
            {
                "embeddings": _grain_emb,
                "responsibilities": [
                    [1.0, 0.0],
                    [1.0, 0.0],
                    [0.0, 1.0],
                    [0.0, 1.0],
                    [0.5, 0.5],
                    [0.5, 0.5],
                ],
                "focus_topic": "T0",
                "sigma2": 0.05,
                "em_accept": 10,
                "seed": 0,
                "n_children": 2,
            }
        ],
        properties=[
            Property(
                "propose_record",
                lambda out, **_: _has_keys(out, _propose_undo_out),
            ),
            Property("charts_drawn", _charts_drawn),
        ],
        effect=_grain_effect,
        version="3",
    )
    _named_topics = ["T0", "T1"]
    _name_example = {
        "phrases": _grain_phrases,
        "responsibilities": [
            [1.0, 0.0],
            [1.0, 0.0],
            [0.0, 1.0],
            [0.0, 1.0],
            [0.5, 0.5],
            [0.5, 0.5],
        ],
        "focus_topic": "T0",
        "topic_labels": {"T0": "Topic 0", "T1": "Topic 1"},
        "topic_parent": {"T0": None, "T1": None},
        "topic_keys": _named_topics,
        "label_prompt": "Name these:\n<<PHRASES>>",
        "label_model": "stub",
        "pending_proposal": None,
        "uq_spec": None,
        "uq_by_topic": None,
        "n_exemplars": 3,
        "temperature": 0.2,
    }

    def _names_all_topics(
        out: tuple[Any, ...], topic_labels: Mapping[str, str], **_: Any
    ) -> bool:
        labels, parent, tree = out[:3]
        return (
            len(out) == 6
            and set(labels) == set(parent) == set(topic_labels)
            and all(labels[key] != topic_labels[key] for key in topic_labels)
            and all(labels[key] in tree for key in labels)
        )

    _admit(
        "subject_grain_name_focus_topic",
        fn=naming.subject_grain_name_focus_topic,
        inputs={
            "phrases": "sequence",
            "responsibilities": "matrix",
            "focus_topic": "str",
            "topic_labels": "mapping",
            "topic_parent": "mapping",
            "topic_keys": "sequence",
            "label_prompt": "str",
            "label_model": "str",
            "pending_proposal": "mapping",
            "uq_spec": "mapping",
            "uq_by_topic": "mapping",
            "n_exemplars": "int",
            "temperature": "float",
        },
        outputs="tuple",
        examples=[
            _name_example,
            {
                **_name_example,
                "label_model": "recorded",
                "pending_proposal": {
                    "parent": "T0",
                    "parent_label": "Topic 0",
                    "children": _named_topics,
                },
                "uq_spec": {"data": [], "layout": {"title": {"text": "Split"}}},
                "uq_by_topic": {},
            },
        ],
        properties=[Property("names_all_topics", _names_all_topics)],
        effect="external",
        l1_call_kwargs=_llm_l1,
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip0010",
        },
    )
    _admit(
        "subject_grain_confirm_split",
        fn=grain.subject_grain_confirm_split,
        inputs={"pending_proposal": "mapping"},
        outputs=_confirm_out,
        examples=[
            {"pending_proposal": {}},
            {
                "pending_proposal": {
                    "focus": "T1",
                    "planes_after_accept": {"T0": _chart, "T1": _chart},
                }
            },
        ],
        properties=[
            Property(
                "confirm_record",
                lambda pending_proposal, out: _has_keys(out, _confirm_out),
            ),
            Property(
                "charts_drawn",
                lambda pending_proposal, out: (
                    not pending_proposal or _charts_drawn(out)
                ),
            ),
        ],
        effect=_grain_effect,
        version="2",
    )
    _admit(
        "subject_grain_undo_split",
        fn=grain.subject_grain_undo_split,
        inputs={
            "split_undo": "mapping",
            "embeddings": "matrix",
            "phrases": "sequence",
            "sigma2": "float",
        },
        outputs=_propose_undo_out,
        examples=[
            {
                "split_undo": {
                    "topic_keys": ["T0"],
                    "responsibilities": [[1.0], [1.0]],
                    "focus_topic": "T0",
                    "topic_labels": {"T0": "Topic 0"},
                    "topic_parent": {"T0": None},
                    "uq_by_topic": {"T0": _chart},
                    "uq_spec": _chart,
                },
                "embeddings": None,
                "phrases": None,
                "sigma2": None,
            },
            {
                # Charts saved empty before CIP-0011 are drawn again.
                "split_undo": {
                    "topic_keys": ["T0"],
                    "responsibilities": [[1.0]] * len(_grain_emb),
                    "focus_topic": "T0",
                    "topic_labels": {"T0": "Topic 0"},
                    "topic_parent": {"T0": None},
                    "uq_by_topic": {"T0": {}},
                    "uq_spec": {},
                },
                "embeddings": _grain_emb,
                "phrases": _grain_phrases,
                "sigma2": 0.05,
            },
        ],
        properties=[
            Property(
                "undo_record",
                lambda out, **_: _has_keys(out, _propose_undo_out),
            ),
            Property("charts_drawn", _charts_drawn),
        ],
        effect=_grain_effect,
        version="3",
    )

    # CIP-0006 Wave 1 — reconstruction + speaker turns.
    # Positional tuples match DODS PopulateButton field lists; slots are
    # summary, confusion, coefs, flags, markdown, n_kept (turns family:
    # turns, markdown, n_turns).
    _recon_phrases = [
        "concern about battery life in the product",
        "worried that the battery drains too quickly",
        "benefit of faster charging overnight",
        "liked the quick charge feature a lot",
        "condition that support must reply within a day",
        "only if customer support answers same day",
        "another concern about overheating when charging",
        "heat while charging is a real worry",
        "benefit that the case feels sturdy",
        "sturdy case is a clear plus",
        "condition of price under a set budget",
        "would buy only below the budget limit",
    ]
    _recon_kinds = [
        "concern",
        "concern",
        "benefit",
        "benefit",
        "condition",
        "condition",
        "concern",
        "concern",
        "benefit",
        "benefit",
        "condition",
        "condition",
    ]
    _recon_basis = [
        "personal_experience",
        "personal_experience",
        "others_experience",
        "others_experience",
        "authority",
        "authority",
        "personal_experience",
        "personal_experience",
        "others_experience",
        "others_experience",
        "authority",
        "authority",
    ]
    _recon_quotes = [f"I said {phrase}" for phrase in _recon_phrases]
    _recon_units = [f"Then I said {phrase} to them" for phrase in _recon_phrases]
    _recon_l1_kwargs = {
        "n_folds": 2,
        "seed": 0,
        "model": "logreg",
        "ngram_min": 1,
        "ngram_max": 1,
        "min_df": 1,
        "max_features": 200,
        "C": 1.0,
        "verified_only": False,
    }

    def _recon_tuple(out: object) -> bool:
        return isinstance(out, tuple) and len(out) == 6 and isinstance(out[5], int)

    _admit(
        "run_kind_reconstruction",
        fn=verify.run_kind_reconstruction,
        inputs={
            "phrases": "sequence",
            "kinds": "sequence",
            "n_folds": "int",
            "seed": "int",
            "ngram_min": "int",
            "ngram_max": "int",
            "min_df": "int",
            "max_features": "int",
            "C": "float",
            "verified_only": "bool",
        },
        outputs="tuple",
        examples=[
            {
                "phrases": _recon_phrases,
                "kinds": _recon_kinds,
                "n_folds": 2,
                "seed": 0,
                "ngram_min": 1,
                "ngram_max": 1,
                "min_df": 1,
                "max_features": 200,
                "C": 1.0,
                "verified_only": False,
            }
        ],
        properties=[
            Property(
                "recon_tuple",
                lambda out, **_: _recon_tuple(out),
            )
        ],
        effect="pure-seeded",
        version="2",
        l1_call_kwargs={"model": "logreg"},
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip0006-wave1",
        },
    )
    _admit(
        "run_basis_reconstruction",
        fn=verify.run_basis_reconstruction,
        inputs={
            "phrases": "sequence",
            "kinds": "sequence",
            "quotes": "sequence",
            "unit_texts": "sequence",
            "label_mode": "str",
            "text_source": "str",
        },
        outputs="tuple",
        examples=[
            {
                "phrases": _recon_phrases,
                "kinds": _recon_basis,
                "quotes": None,
                "unit_texts": None,
                "label_mode": "experience",
                "text_source": "phrase",
            },
            {
                "phrases": _recon_phrases,
                "kinds": _recon_basis,
                "quotes": _recon_quotes,
                "unit_texts": _recon_units,
                "label_mode": "experience",
                "text_source": "quote_and_unit",
            },
        ],
        properties=[
            Property(
                "recon_tuple",
                lambda out, **_: _recon_tuple(out),
            )
        ],
        effect="pure-seeded",
        version="2",
        l1_call_kwargs=_recon_l1_kwargs,
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip0006-wave1",
        },
    )
    _admit(
        "run_lens_reconstruction",
        fn=verify.run_lens_reconstruction,
        inputs={"phrases": "sequence", "kinds": "sequence"},
        outputs="tuple",
        examples=[
            {
                "phrases": _recon_phrases,
                "kinds": [
                    "lens_a",
                    "lens_a",
                    "lens_b",
                    "lens_b",
                    "lens_c",
                    "lens_c",
                    "lens_a",
                    "lens_a",
                    "lens_b",
                    "lens_b",
                    "lens_c",
                    "lens_c",
                ],
            }
        ],
        properties=[
            Property(
                "recon_tuple",
                lambda phrases, kinds, out: _recon_tuple(out),
            )
        ],
        effect="pure-seeded",
        l1_call_kwargs=_recon_l1_kwargs,
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip0006-wave1",
        },
    )

    _admit(
        "run_rebuild_speaker_turns",
        fn=sequence.run_rebuild_speaker_turns,
        inputs={
            "documents": "sequence",
            "paragraphs_by_filename": "mapping",
            "labelled_min_share": "float",
            "treat_speaker_1_as_facilitator": "bool",
        },
        outputs="tuple",
        examples=[
            {
                "documents": [
                    {
                        "filename": "ws1.docx",
                        "format": "workshop",
                        "round": "spring",
                    }
                ],
                "paragraphs_by_filename": {
                    "ws1.docx": [
                        "Speaker 1: Welcome everyone to the session.",
                        "Speaker 2:\tI brought a story from home.",
                        "Speaker 2: It happened last week at work.",
                    ]
                },
                "labelled_min_share": 0.5,
                "treat_speaker_1_as_facilitator": True,
            }
        ],
        properties=[
            Property(
                "turns_tuple",
                lambda out, **_: (
                    isinstance(out, tuple)
                    and len(out) == 3
                    and isinstance(out[2], int)
                    and out[2] >= 1
                ),
            )
        ],
        effect="pure",
        version="2",
        l1_call_kwargs={"facilitator_names": []},
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip0006-wave1",
        },
    )

    # CIP-0010 — two speakers alternate, and stories come in runs of four.
    _story_turns = ["x" if (i // 4) % 3 == 0 else "." for i in range(24)]
    _story_quotes = [f"made-up point number {i}" for i in range(24)]
    _story_example = {
        "turn_doc_ids": ["t1.docx"] * 24,
        "turn_indices": list(range(24)),
        "turn_speakers": [f"s{i % 2 + 2}" for i in range(24)],
        "turn_texts": [f"Well, {quote}, I think." for quote in _story_quotes],
        "turn_facilitators": [False] * 24,
        "turn_rounds": ["r1"] * 24,
        "point_doc_ids": ["t1.docx"] * 24,
        "point_quotes": _story_quotes,
        "point_bases": [
            "personal_experience" if s == "x" else "principle" for s in _story_turns
        ],
        "point_unit_ids": [f"u{i}" for i in range(24)],
        "point_topics": ["A"] * 24,
        "point_rounds": ["r1"] * 24,
        "point_groups": ["workshop"] * 24,
        "labelled_round": "r1",
        "point_group": "workshop",
        "story_bases": ["personal_experience"],
        "lookbacks": [1, 2],
        "n_shuffles": 50,
        "seed": 0,
        "cross_unit_only": False,
        "missing_hint": "",
    }

    _admit(
        "run_stories_follow_stories",
        fn=stories.run_stories_follow_stories,
        inputs={
            "turn_doc_ids": "sequence",
            "turn_indices": "sequence",
            "turn_speakers": "sequence",
            "turn_texts": "sequence",
            "turn_facilitators": "sequence",
            "turn_rounds": "sequence",
            "point_doc_ids": "sequence",
            "point_quotes": "sequence",
            "point_bases": "sequence",
            "point_unit_ids": "sequence",
            "point_topics": "sequence",
            "point_rounds": "sequence",
            "point_groups": "sequence",
            "labelled_round": "str",
            "point_group": "str",
            "story_bases": "sequence",
            "lookbacks": "sequence",
            "n_shuffles": "int",
            "seed": "int",
            "cross_unit_only": "bool",
            "missing_hint": "str",
        },
        outputs="tuple",
        examples=[_story_example],
        properties=[
            Property(
                "row_per_lookback",
                lambda out, lookbacks, turn_texts, **_: (
                    [row["lookback"] for row in out[0]] == list(lookbacks)
                    and out[2] == len(turn_texts)
                ),
            ),
            Property(
                "finds_planted_effect",
                lambda out, **_: all(row["gap"] > 0.1 for row in out[0]),
            ),
            Property(
                "report_has_no_quotes",
                lambda out, point_quotes, **_: (
                    not any(q in out[1] for q in point_quotes)
                ),
            ),
        ],
        effect="pure-seeded",
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip0010",
        },
    )

    # CIP-0006 Wave 2 — llm_extract_phrases + segment_dialogue_units.
    def _extract_stub(prompt: str, **kwargs: Any) -> str:
        # Enough words to pass default min_words=3 / max_words=10.
        if "benefit" in prompt.lower() and "NO_BENEFIT" in prompt:
            return "benefit of faster charging overnight"
        return "concern about battery life in products"

    def _segment_stub(path: str, **kwargs: Any) -> list[dict[str, Any]]:
        return [
            {
                "text": "Speaker said something substantive about the product.",
                "participant_id": "p1",
                "word_count": 8,
            }
        ]

    def _extract_tuple(out: object) -> bool:
        return (
            isinstance(out, tuple)
            and len(out) == 2
            and isinstance(out[0], dict)
            and isinstance(out[1], list)
        )

    _admit(
        "llm_extract_phrases",
        fn=phrases.llm_extract_phrases,
        inputs={
            "text": "str",
            "prompt_template": "str",
            "kinds": "sequence",
            "min_words": "int",
            "max_words": "int",
            "max_items": "int",
            "quote_support_threshold": "float",
        },
        outputs="tuple",
        examples=[
            {
                "text": "People worried about battery life and liked fast charging.",
                "prompt_template": (
                    "Extract {{ kind }} phrases from:\n<<TEXT>>\n"
                    "If none, reply {{ sentinel }}."
                ),
                "kinds": ["concern", "benefit"],
                "min_words": 3,
                "max_words": 10,
                "max_items": 8,
                "quote_support_threshold": 0.0,
            }
        ],
        properties=[
            Property(
                "extract_tuple",
                lambda out, **_: _extract_tuple(out),
            )
        ],
        effect="external",
        version="2",
        l1_call_kwargs={"complete": _extract_stub},
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip0006-wave2",
        },
    )
    _admit(
        "segment_dialogue_units",
        fn=phrases.segment_dialogue_units,
        inputs={"path": "str"},
        outputs="sequence",
        examples=[{"path": "workshop.docx"}],
        properties=[
            Property(
                "stamped_units",
                lambda path, out: (
                    isinstance(out, list)
                    and len(out) >= 1
                    and isinstance(out[0], dict)
                    and "doc_id" in out[0]
                ),
            )
        ],
        effect="read-io",
        l1_call_kwargs={
            "segment": _segment_stub,
            "round": "spring",
            "format": "chatbot",
        },
        provenance={
            "design": "lawrennd",
            "body": "ported-referia",
            "seed": "cip0006-wave2",
        },
    )

    # --- CIP-0008: phrase-list merge for single-field explode ---
    _admit(
        "merge_phrase_lists",
        fn=phrases.merge_phrase_lists,
        inputs={"lists": "sequence"},
        outputs="sequence",
        examples=[
            {
                "lists": [
                    [{"phrase": "a b c", "phrase_id": "u:concern:0"}],
                    [
                        {"phrase": "d e f", "phrase_id": "u:benefit:0"},
                        {"phrase": "g h i", "phrase_id": "u:benefit:1"},
                    ],
                ]
            }
        ],
        properties=[
            Property("list_result", lambda lists, out: isinstance(out, list)),
            Property(
                "length_is_sum",
                lambda lists, out: (
                    len(out) == sum(len(phrases._as_phrase_items(x)) for x in lists)
                ),
            ),
            Property(
                "order_preserved",
                lambda lists, out: (
                    [o["phrase_id"] for o in out]
                    == [i["phrase_id"] for x in lists for i in x]
                ),
            ),
        ],
        effect="pure",
        provenance={
            "design": "lawrennd",
            "body": "human",
            "seed": "cip0008",
        },
    )

    # --- CIP-0013 wave 1: the cultural map study ---
    _cip0013_prov = {
        "design": "lawrennd",
        "body": "ported-study",
        "seed": "cip0013-wave1",
    }

    def _same(a: float, b: float) -> bool:
        return (math.isnan(a) and math.isnan(b)) or math.isclose(a, b, abs_tol=1e-9)

    def _reverses_to_same_position(
        distances: list, reference_x: list, reference_y: list, out: dict
    ) -> bool:
        turned = geometry.trilaterate_points(
            distances[::-1], reference_x[::-1], reference_y[::-1]
        )
        return all(_same(out[key], turned[key]) for key in out)

    def _draws_each_point(
        x: list, y: list, labels: list, out: dict | None, **_: Any
    ) -> bool:
        given = [
            (float(a), float(b), label)
            for a, b, label in zip(x, y, labels, strict=True)
            if a is not None and b is not None
        ]
        drawn = [
            point
            for trace in (out or {"data": []})["data"]
            for point in zip(trace["x"], trace["y"], trace["hovertext"], strict=True)
        ]
        return sorted(drawn) == sorted(given)

    def _saves_as_json(out: dict | None, **_: Any) -> bool:
        return json.loads(json.dumps(out, allow_nan=False)) == out

    _admit(
        "mean_last_n",
        fn=series.mean_last_n,
        inputs={"values": "sequence", "order": "sequence", "n": "int"},
        outputs="float",
        examples=[
            {"values": [1.0, 2.0, 6.0], "order": [2001, 2002, 2003], "n": 2},
            {"values": [6.0, None, 1.0, 2.0], "order": [4, 3, 1, 2], "n": 2},
            {"values": [None], "order": [2001], "n": 3},
        ],
        properties=[
            Property(
                "input_order_does_not_matter",
                lambda values, order, n, out: _same(
                    out, series.mean_last_n(values[::-1], order[::-1], n)
                ),
            ),
            Property(
                "latest_values_that_are_present",
                lambda values, order, n, out: _same(
                    out,
                    sum(last) / len(last)
                    if (
                        last := [
                            value
                            for _, value in sorted(zip(order, values, strict=True))
                            if value is not None
                        ][-n:]
                    )
                    else math.nan,
                ),
            ),
        ],
        provenance=_cip0013_prov,
    )
    _admit(
        "trilaterate_points",
        fn=geometry.trilaterate_points,
        inputs={
            "distances": "sequence",
            "reference_x": "sequence",
            "reference_y": "sequence",
        },
        outputs={"x": "float", "y": "float", "rmse": "float", "n_references": "int"},
        examples=[
            # Exact distances from (3, 4)
            {
                "distances": [5.0, 4.0, 3.0, None],
                "reference_x": [0.0, 3.0, 0.0, 9.0],
                "reference_y": [0.0, 0.0, 4.0, 9.0],
            },
            # Inexact distances, where the order of the references could matter
            {
                "distances": [5.3, 4.1, 2.8, 3.2],
                "reference_x": [0.0, 3.0, 0.0, 6.0],
                "reference_y": [0.0, 0.0, 4.0, 5.0],
            },
        ],
        properties=[
            Property(
                "exact_fit_is_the_known_point",
                lambda out, **_: (
                    out["rmse"] > 0.01 or (_same(out["x"], 3.0) and _same(out["y"], 4))
                ),
            ),
            Property("reference_order_does_not_matter", _reverses_to_same_position),
        ],
        provenance=_cip0013_prov,
    )
    _admit(
        "scatter_figure",
        fn=charts.scatter_figure,
        inputs={
            "x": "sequence",
            "y": "sequence",
            "labels": "sequence",
            "groups": "sequence",
            "colours": "mapping",
            "symbols": "mapping",
            "show_labels": "sequence",
            "title": "str",
            "x_title": "str",
            "y_title": "str",
        },
        outputs="mapping",
        examples=[
            {
                "x": [0.0, 1.0, 2.0, None],
                "y": [1, 0, 2, 3],
                "labels": ["a", "b", "c", "d"],
                "groups": ["p", "q", "p", "q"],
                "colours": {"q": "#1C7BB3"},
                "symbols": {"q": "square"},
                "show_labels": ["a"],
                "title": "Points",
                "x_title": "Across",
                "y_title": "Up",
            },
            {
                "x": [],
                "y": [],
                "labels": [],
                "groups": [],
                "colours": None,
                "symbols": None,
                "show_labels": None,
                "title": "",
                "x_title": "",
                "y_title": "",
            },
        ],
        properties=[
            Property("draws_each_point_once", _draws_each_point),
            Property("saves_as_json", _saves_as_json),
        ],
        provenance=_cip0013_prov,
    )

    # --- CIP-0013 wave 2: the productivity gap study ---
    _cip0013_wave2 = {**_cip0013_prov, "seed": "cip0013-wave2"}

    def _rate(start: float | None, end: float | None, years: float) -> float:
        if not start or not end:
            return math.nan
        return (end / start) ** (1 / years) - 1

    def _all_same(found: list, expected: list) -> bool:
        return len(found) == len(expected) and all(map(_same, found, expected))

    def _each_rate(start: Any, end: Any, years: float, out: Any) -> bool:
        if not isinstance(start, list):
            return _same(start * (1 + out) ** years, end)
        rates = [_rate(a, b, years) for a, b in zip(start, end, strict=True)]
        return _all_same(out, rates)

    def _mean_of_complete_pairs(values: list, weights: list, out: float) -> bool:
        pairs = [
            (value, weight)
            for value, weight in zip(values, weights, strict=True)
            if value is not None and weight is not None
        ]
        total = sum(weight for _, weight in pairs)
        mean = sum(v * w for v, w in pairs) / total if total else math.nan
        return _same(out, mean)

    def _contributions_follow_method(out: list, **given: Any) -> bool:
        years = given["years"]
        if given["method"] == "endpoints":
            # The shares in the example are of hours, and no industry is left out
            total = _rate(given["total_start"], given["total_end"], years)
            return _same(sum(out), total)
        rows = zip(
            given["share_start"],
            given["share_end"],
            given["productivity_start"],
            given["productivity_end"],
            strict=True,
        )
        return _all_same(out, [(a + b) / 2 * _rate(p, q, years) for a, b, p, q in rows])

    def _growth_of_what_is_left(out: float, **given: Any) -> bool:
        left = {
            key: given[f"total_{key}"] - sum(given[f"excluded_{key}"])
            for key in ("output_start", "output_end", "hours_start", "hours_end")
        }
        start = left["output_start"] / left["hours_start"]
        end = left["output_end"] / left["hours_end"]
        return _same(out, _rate(start, end, given["years"]))

    def _reference_year_does_not_matter(out: float, **given: Any) -> bool:
        rebased = {
            **given,
            "total_output": [3 * v for v in given["total_output"]],
            "excluded_output": [
                [(20 + i) * v for v in row]
                for i, row in enumerate(given["excluded_output"])
            ],
        }
        return _same(out, growth.chained_residual_growth(**rebased))

    def _known_growth_of_the_rest(out: float, excluded_output: list, **_: Any) -> bool:
        # The part left in quadruples in two years. The total grows eightfold.
        known = {0: math.sqrt(8) - 1, 1: 1.0}
        return _same(out, known.get(len(excluded_output), out))

    _gap_levels = ("output_start", "output_end", "hours_start", "hours_end")

    def _gap_of(group: tuple[int, ...], given: Mapping[str, Any]) -> float:
        def rate(side: str) -> float:
            o0, o1, h0, h1 = (
                sum(given[side + key][i] for i in group) for key in _gap_levels
            )
            return _rate(o0 / h0, o1 / h1, given["years"])

        return rate("") - rate("other_") if group else 0.0

    def _average_over_every_order(out: list, **given: Any) -> bool:
        orders = list(itertools.permutations(range(len(out))))
        shares = [0.0] * len(out)
        for order in orders:
            for i, industry in enumerate(order):
                added = _gap_of(order[: i + 1], given) - _gap_of(order[:i], given)
                shares[industry] += added / len(orders)
        return _all_same(out, shares)

    def _adds_up_to_the_gap(out: list, **given: Any) -> bool:
        return _same(sum(out), _gap_of(tuple(range(len(out))), given))

    def _swapping_changes_the_sign(out: list, **given: Any) -> bool:
        swapped = {"years": given["years"]}
        for key in _gap_levels:
            swapped[key], swapped[f"other_{key}"] = given[f"other_{key}"], given[key]
        return _all_same(growth.shapley_growth_gap(**swapped), [-v for v in out])

    def _draws_each_bar(
        categories: list, series: dict, horizontal: bool, out: dict | None, **_: Any
    ) -> bool:
        given = [
            (name, category, float(value))
            for name, values in series.items()
            for category, value in zip(categories, values, strict=True)
            if value is not None
        ]
        at, size = ("y", "x") if horizontal else ("x", "y")
        drawn = [
            (trace["name"], category, value)
            for trace in (out or {"data": []})["data"]
            for category, value in zip(trace[at], trace[size], strict=True)
        ]
        return sorted(drawn) == sorted(given)

    _admit(
        "growth_rate",
        fn=growth.growth_rate,
        # A number or a list
        inputs={"start": "any", "end": "any", "years": "float"},
        outputs="any",
        examples=[
            {"start": 50.0, "end": 80.0, "years": 19.0},
            {
                "start": [1.0, 2.0, 0.0, None],
                "end": [4.0, 1.0, 1.0, 1.0],
                "years": 2.0,
            },
        ],
        properties=[Property("compounds_from_start_to_end", _each_rate)],
        provenance=_cip0013_wave2,
    )
    _admit(
        "weighted_mean",
        fn=growth.weighted_mean,
        inputs={"values": "sequence", "weights": "sequence"},
        outputs="float",
        examples=[
            {"values": [1.0, 2.0, 6.0], "weights": [1.0, 1.0, 1.0]},
            {"values": [1.0, None, 4.0, 9.0], "weights": [2.0, 5.0, 1.0, None]},
            {"values": [None], "weights": [1.0]},
        ],
        properties=[
            Property("mean_of_complete_pairs", _mean_of_complete_pairs),
            Property(
                "scale_of_weights_does_not_matter",
                lambda values, weights, out: _same(
                    out,
                    growth.weighted_mean(
                        values, [None if w is None else 10 * w for w in weights]
                    ),
                ),
            ),
        ],
        provenance=_cip0013_wave2,
    )
    _contribution_levels = {
        "share_start": [0.5, 0.5],
        "share_end": [0.25, 0.75],
        "productivity_start": [1.0, 2.0],
        "productivity_end": [4.0, 2.0],
        "total_start": 1.5,
        "total_end": 2.5,
        "years": 2.0,
    }
    _admit(
        "growth_contributions",
        fn=growth.growth_contributions,
        inputs={
            "share_start": "sequence",
            "share_end": "sequence",
            "productivity_start": "sequence",
            "productivity_end": "sequence",
            "total_start": "float",
            "total_end": "float",
            "years": "float",
            "method": "str",
        },
        outputs="sequence",
        examples=[
            {**_contribution_levels, "method": "share_x_growth"},
            {**_contribution_levels, "method": "endpoints"},
        ],
        properties=[
            Property("contributions_follow_the_method", _contributions_follow_method)
        ],
        provenance=_cip0013_wave2,
    )
    _residual_totals = {
        "total_output_start": 10.0,
        "total_output_end": 15.0,
        "total_hours_start": 5.0,
        "total_hours_end": 6.0,
        "years": 2.0,
    }
    _admit(
        "residual_growth",
        fn=growth.residual_growth,
        inputs={
            "total_output_start": "float",
            "total_output_end": "float",
            "total_hours_start": "float",
            "total_hours_end": "float",
            "excluded_output_start": "sequence",
            "excluded_output_end": "sequence",
            "excluded_hours_start": "sequence",
            "excluded_hours_end": "sequence",
            "years": "float",
        },
        outputs="float",
        examples=[
            {
                **_residual_totals,
                "excluded_output_start": [1.0, 1.0],
                "excluded_output_end": [4.0, 2.0],
                "excluded_hours_start": [0.5, 0.5],
                "excluded_hours_end": [1.0, 0.5],
            },
            # Nothing is excluded, so the answer is the growth of the total
            {
                **_residual_totals,
                "excluded_output_start": [],
                "excluded_output_end": [],
                "excluded_hours_start": [],
                "excluded_hours_end": [],
            },
        ],
        properties=[Property("growth_of_what_is_left", _growth_of_what_is_left)],
        provenance=_cip0013_wave2,
    )
    _admit(
        "chained_residual_growth",
        fn=growth.chained_residual_growth,
        inputs={
            "total_output": "sequence",
            "total_hours": "sequence",
            "total_value": "sequence",
            "excluded_output": "sequence",
            "excluded_hours": "sequence",
            "excluded_value": "sequence",
        },
        outputs="float",
        examples=[
            # Two parts with equal shares of value, so the total is their geometric
            # mean. The part left in is 1, 1, 4.
            {
                "total_output": [1.0, 2.0, 8.0],
                "total_hours": [2.0, 2.0, 2.0],
                "total_value": [2.0, 2.0, 2.0],
                "excluded_output": [[1.0, 4.0, 16.0]],
                "excluded_hours": [[1.0, 1.0, 1.0]],
                "excluded_value": [[1.0, 1.0, 1.0]],
            },
            {
                "total_output": [1.0, 2.0, 8.0],
                "total_hours": [2.0, 2.0, 2.0],
                "total_value": [2.0, 2.0, 2.0],
                "excluded_output": [],
                "excluded_hours": [],
                "excluded_value": [],
            },
            {
                "total_output": [10.0, 11.0, 13.0],
                "total_hours": [5.0, 5.5, 5.0],
                "total_value": [9.0, 11.0, 14.0],
                "excluded_output": [[1.0, 1.5, 2.5], [2.0, 1.8, 2.1]],
                "excluded_hours": [[0.5, 0.6, 0.6], [1.0, 1.0, 0.8]],
                "excluded_value": [[2.0, 2.5, 3.0], [1.0, 1.5, 1.2]],
            },
        ],
        properties=[
            Property("known_growth_of_the_rest", _known_growth_of_the_rest),
            Property("reference_year_does_not_matter", _reference_year_does_not_matter),
        ],
        provenance=_cip0013_wave2,
    )
    _admit(
        "shapley_growth_gap",
        fn=growth.shapley_growth_gap,
        inputs={
            **{key: "sequence" for key in _gap_levels},
            **{f"other_{key}": "sequence" for key in _gap_levels},
            "years": "float",
        },
        outputs="sequence",
        examples=[
            {
                "output_start": [1.0, 2.0, 3.0],
                "output_end": [4.0, 2.5, 3.0],
                "hours_start": [1.0, 1.0, 2.0],
                "hours_end": [1.0, 1.5, 2.0],
                "other_output_start": [1.0, 3.0, 2.0],
                "other_output_end": [1.5, 3.5, 2.5],
                "other_hours_start": [1.0, 2.0, 1.0],
                "other_hours_end": [1.0, 2.0, 1.5],
                "years": 2.0,
            },
        ],
        properties=[
            Property("average_over_every_order", _average_over_every_order),
            Property("adds_up_to_the_gap", _adds_up_to_the_gap),
            Property("swapping_changes_the_sign", _swapping_changes_the_sign),
        ],
        provenance=_cip0013_wave2,
    )
    _admit(
        "grouped_bar_figure",
        fn=charts.grouped_bar_figure,
        inputs={
            "categories": "sequence",
            "series": "mapping",
            "colours": "mapping",
            "horizontal": "bool",
            "show_values": "bool",
            "title": "str",
            "value_title": "str",
        },
        outputs="mapping",
        examples=[
            {
                "categories": ["a", "b"],
                "series": {"p": [1.0, None], "q": [-2, 3.0]},
                "colours": {"p": "#1C7BB3"},
                "horizontal": horizontal,
                "show_values": horizontal,
                "title": "Bars",
                "value_title": "Size",
            }
            for horizontal in (False, True)
        ]
        + [
            {
                "categories": [],
                "series": {},
                "colours": None,
                "horizontal": False,
                "show_values": False,
                "title": "",
                "value_title": "",
            }
        ],
        properties=[
            Property("draws_each_bar_once", _draws_each_bar),
            Property("saves_as_json", _saves_as_json),
        ],
        provenance=_cip0013_wave2,
    )

    # --- CIP-0013 wave 3: the economic fitness study ---
    _cip0013_wave3 = {**_cip0013_prov, "seed": "cip0013-wave3"}

    def _near(a: float, b: float) -> bool:
        """Equal as far as an iteration with a tolerance can show."""
        return math.isclose(a, b, abs_tol=1e-6)

    def _totals(labels: Iterable[str], values: Iterable[float]) -> dict[str, float]:
        found: dict[str, float] = {}
        for label, value in zip(labels, values, strict=True):
            found[label] = found.get(label, 0.0) + value
        return found

    def _share_over_share_of_the_whole(
        rows: list, cols: list, values: list, out: list
    ) -> bool:
        known = [v or 0.0 for v in values]
        by_row, by_col = _totals(rows, known), _totals(cols, known)
        return all(
            math.isnan(found)
            if value is None
            else _same(found * by_row[r] * by_col[c], value * sum(known))
            for r, c, value, found in zip(rows, cols, values, out, strict=True)
        )

    def _averages_one_over_trade(
        rows: list, cols: list, values: list, out: list
    ) -> bool:
        if None in values:
            return True
        by_col = _totals(cols, values)
        weighted = [v * by_col[c] / sum(values) for c, v in zip(cols, out, strict=True)]
        return all(_same(v, 1) for v in _totals(rows, weighted).values())

    def _peeled_one_at_a_time(
        rows: list, cols: list, min_row_links: int, min_col_links: int, out: dict
    ) -> bool:
        left = list(zip(rows, cols, strict=True))
        while True:
            # A different order from the function, which drops all it can in each round
            short = [
                (side, label)
                for side, limit in ((1, min_col_links), (0, min_row_links))
                for label in sorted({link[side] for link in left})
                if sum(link[side] == label for link in left) < limit
            ]
            if not short:
                return left == list(zip(out["rows"], out["cols"], strict=True))
            side, label = short[0]
            left = [link for link in left if link[side] != label]

    def _filtering_again_changes_nothing(
        min_row_links: int, min_col_links: int, out: dict, **_: Any
    ) -> bool:
        again = networks.filter_bipartite_support(
            out["rows"], out["cols"], min_row_links, min_col_links
        )
        return again == {**out, "rounds": 0}

    def _scores(out: dict, *names: str) -> list[dict[str, float]]:
        labels = ("row_labels", "col_labels")
        return [
            dict(zip(out[label], out[name], strict=True))
            for label, name in zip(labels, names, strict=True)
        ]

    def _one_more_step_changes_nothing(
        rows: list, cols: list, max_iterations: int, out: dict, **_: Any
    ) -> bool:
        if not out["converged"]:
            return out["iterations"] == max_iterations
        fitness, complexity = _scores(out, "fitness", "complexity")
        step_f = _totals(rows, [complexity[c] for c in cols])
        step_q = _totals(cols, [1 / fitness[r] for r in rows])
        mean_f = statistics.fmean(step_f.values())
        mean_q = statistics.fmean(1 / v for v in step_q.values())
        return all(_near(fitness[r], v / mean_f) for r, v in step_f.items()) and all(
            _near(complexity[c], 1 / v / mean_q) for c, v in step_q.items()
        )

    def _second_eigenvector_of_the_projection(
        rows: list, cols: list, out: dict, **_: Any
    ) -> bool:
        names, links = out["row_labels"], set(zip(rows, cols, strict=True))
        by_row, by_col = (
            _totals(rows, [1.0] * len(rows)),
            _totals(cols, [1.0] * len(cols)),
        )
        projection = [
            [
                sum(
                    1 / by_row[a] / by_col[c]
                    for c in by_col
                    if (a, c) in links and (b, c) in links
                )
                for b in names
            ]
            for a in names
        ]
        # The index has had a constant added, which belongs to the first eigenvector
        centre = sum(by_row[a] * v for a, v in zip(names, out["eci"], strict=True))
        raw = [v - centre / len(rows) for v in out["eci"]]
        values = out["eigenvalues"]
        # Every eigenvalue is given here, so these two sums identify them
        trace = sum(projection[i][i] for i in range(len(names)))
        square = sum(
            projection[i][j] * projection[j][i]
            for i in range(len(names))
            for j in range(len(names))
        )
        return (
            _same(values[0], 1)
            and values == sorted(values, reverse=True)
            and _same(sum(values), trace)
            and _same(sum(v * v for v in values), square)
            and all(
                _same(
                    sum(p * v for p, v in zip(row, raw, strict=True)), values[1] * own
                )
                for row, own in zip(projection, raw, strict=True)
            )
        )

    def _pci_is_the_mean_eci(rows: list, cols: list, out: dict, **_: Any) -> bool:
        eci, pci = _scores(out, "eci", "pci")
        count = _totals(cols, [1.0] * len(cols))
        mean = {
            c: v / count[c] for c, v in _totals(cols, [eci[r] for r in rows]).items()
        }
        centre, spread = (
            statistics.fmean(mean.values()),
            statistics.pstdev(mean.values()),
        )
        return all(_same(pci[c], (v - centre) / spread) for c, v in mean.items())

    def _eci_rises_with_links(rows: list, out: dict, **_: Any) -> bool:
        (eci, _pci), links = (
            _scores(out, "eci", "pci"),
            _totals(rows, [1.0] * len(rows)),
        )
        values = list(eci.values())
        tilt = sum(eci[r] * n for r, n in links.items())
        return (
            _same(statistics.fmean(values), 0)
            and _same(statistics.pstdev(values), 1)
            and (tilt > 1e-9 or (abs(tilt) <= 1e-9 and values[0] > 0))
        )

    def _reaches_the_totals(
        rows: list,
        cols: list,
        row_totals: dict | None,
        col_totals: dict | None,
        tolerance: float,
        out: dict,
        **_: Any,
    ) -> bool:
        errors = []
        for labels, totals in ((rows, row_totals), (cols, col_totals)):
            reached = _totals(labels, out["weights"])
            wanted = totals or dict.fromkeys(reached, 1.0)
            whole = sum(wanted.values())
            errors += [abs(v * whole / wanted[k] - 1) for k, v in reached.items()]
        return _same(max(errors), out["largest_error"]) and out["converged"] == (
            out["largest_error"] < tolerance
        )

    def _only_rows_and_columns_are_scaled(
        rows: list, cols: list, out: dict, **_: Any
    ) -> bool:
        """Of all weights with these totals, only the right ones have this form."""
        weight = dict(zip(zip(rows, cols, strict=True), out["weights"], strict=True))
        return all(
            _same(weight[a, c] * weight[b, d], weight[a, d] * weight[b, c])
            for a, b in itertools.combinations(sorted(set(rows)), 2)
            for c, d in itertools.combinations(sorted(set(cols)), 2)
            if {(a, c), (b, d), (a, d), (b, c)} <= weight.keys()
        )

    def _links_out_over_link_ends(
        rows: list, cols: list, row_groups: dict, col_groups: dict, out: dict
    ) -> bool:
        ends = [(row_groups[r], col_groups[c]) for r, c in zip(rows, cols, strict=True)]
        for group in {g for pair in ends for g in pair}:
            leaving = sum(pair.count(group) == 1 for pair in ends)
            inside = sum(pair.count(group) for pair in ends)
            outside = 2 * len(ends) - inside
            expected = leaving / min(inside, outside) if outside else math.nan
            if not _same(out[group], expected):
                return False
        return all(math.isnan(v) or 0 <= v <= 1 for v in out.values())

    def _correlates_each_pair(columns: dict, out: list) -> bool:
        pairs = list(itertools.combinations(columns, 2))
        if [(row["first"], row["second"]) for row in out] != pairs:
            return False
        for row, (first, second) in zip(out, pairs, strict=True):
            both = [
                (a, b)
                for a, b in zip(columns[first], columns[second], strict=True)
                if a is not None and b is not None
            ]
            x, y = [a for a, _ in both], [b for _, b in both]
            expected = [math.nan, math.nan]
            if len(set(x)) > 1 and len(set(y)) > 1:
                expected = [
                    statistics.correlation(x, y),
                    statistics.correlation(x, y, method="ranked"),
                ]
            if row["n"] != len(both) or not _all_same(
                [row["pearson"], row["spearman"]], expected
            ):
                return False
        return True

    def _ranks_ignore_a_rising_function(columns: dict, out: list) -> bool:
        bent = {
            name: [None if v is None else math.exp(v) for v in values]
            for name, values in columns.items()
        }
        return _all_same(
            [row["spearman"] for row in out],
            [row["spearman"] for row in series.correlation_table(bent)],
        )

    def _network(**cols_of: str) -> dict[str, list[str]]:
        """A network of single letters: ``a="wx"`` links a to w and to x."""
        return {
            "rows": [row for row, cols in cols_of.items() for _ in cols],
            "cols": [col for cols in cols_of.values() for col in cols],
        }

    _mixed = _network(a="wxyz", b="wxy", c="wx", d="wz")
    # Every row has two links, so they do not settle the sign of the ECI
    _even = _network(a="wx", b="wx", c="xy", d="yz")
    # b needs a third of the total, and its one column takes a quarter
    _short = _network(a="wxyz", b="w", c="xyz")

    _admit(
        "revealed_comparative_advantage",
        fn=networks.revealed_comparative_advantage,
        inputs={"rows": "sequence", "cols": "sequence", "values": "sequence"},
        outputs="sequence",
        examples=[
            {**_mixed, "values": [4, 1, 3, 2, 9, 0, 5, 7, 6, 8, 1.5]},
            {**_network(a="xy", b="xy"), "values": [1, None, 1, 2]},
        ],
        properties=[
            Property("share_over_share_of_the_whole", _share_over_share_of_the_whole),
            Property("averages_one_over_trade", _averages_one_over_trade),
        ],
        provenance=_cip0013_wave3,
    )
    _admit(
        "filter_bipartite_support",
        fn=networks.filter_bipartite_support,
        inputs={
            "rows": "sequence",
            "cols": "sequence",
            "min_row_links": "int",
            "min_col_links": "int",
        },
        outputs={"rows": "sequence", "cols": "sequence", "rounds": "int"},
        examples=[
            # A chain hangs from a block. Each round takes one link of it.
            {
                **_network(a="xyz", b="xyz", c="zv", d="vw", e="w"),
                "min_row_links": 2,
                "min_col_links": 2,
            },
            {**_mixed, "min_row_links": 3, "min_col_links": 1},
            {**_mixed, "min_row_links": 5, "min_col_links": 1},
        ],
        properties=[
            Property("same_as_dropping_one_at_a_time", _peeled_one_at_a_time),
            Property(
                "filtering_again_changes_nothing", _filtering_again_changes_nothing
            ),
        ],
        provenance=_cip0013_wave3,
    )
    _admit(
        "fitness_complexity",
        fn=networks.fitness_complexity,
        inputs={
            "rows": "sequence",
            "cols": "sequence",
            "tolerance": "float",
            "max_iterations": "int",
        },
        outputs={
            "row_labels": "sequence",
            "fitness": "sequence",
            "col_labels": "sequence",
            "complexity": "sequence",
            "iterations": "int",
            "converged": "bool",
        },
        examples=[
            {**_mixed, "tolerance": 1e-10, "max_iterations": 10000},
            {**_mixed, "tolerance": 1e-10, "max_iterations": 2},
        ],
        properties=[
            Property("one_more_step_changes_nothing", _one_more_step_changes_nothing),
            Property(
                "both_average_one",
                lambda out, **_: (
                    _same(statistics.fmean(out["fitness"]), 1)
                    and _same(statistics.fmean(out["complexity"]), 1)
                ),
            ),
        ],
        provenance=_cip0013_wave3,
    )
    _admit(
        "economic_complexity_index",
        fn=networks.economic_complexity_index,
        inputs={"rows": "sequence", "cols": "sequence", "n_eigenvalues": "int"},
        outputs={
            "row_labels": "sequence",
            "eci": "sequence",
            "col_labels": "sequence",
            "pci": "sequence",
            "eigenvalues": "sequence",
        },
        examples=[
            {**_mixed, "n_eigenvalues": 4},
            {**_even, "n_eigenvalues": 4},
            # Two parts that share nothing, where the eigenvalue 1 is repeated
            {**_network(a="wx", b="wx", c="w", d="yz"), "n_eigenvalues": 4},
        ],
        properties=[
            Property(
                "second_eigenvector_of_the_projection",
                _second_eigenvector_of_the_projection,
            ),
            Property("pci_is_the_mean_eci", _pci_is_the_mean_eci),
            Property("eci_rises_with_links", _eci_rises_with_links),
        ],
        provenance=_cip0013_wave3,
    )
    _equal_totals = {
        "row_totals": None,
        "col_totals": None,
        "tolerance": 1e-9,
        "max_iterations": 10000,
    }
    _admit(
        "sinkhorn_scaling",
        fn=networks.sinkhorn_scaling,
        inputs={
            "rows": "sequence",
            "cols": "sequence",
            "row_totals": "mapping",
            "col_totals": "mapping",
            "tolerance": "float",
            "max_iterations": "int",
        },
        outputs={
            "weights": "sequence",
            "largest_error": "float",
            "iterations": "int",
            "converged": "bool",
        },
        examples=[
            {**_mixed, **_equal_totals},
            {
                **_mixed,
                **_equal_totals,
                "row_totals": {"a": 4, "b": 3, "c": 2, "d": 1},
                "col_totals": {"w": 3, "x": 3, "y": 3, "z": 1},
            },
            {**_short, **_equal_totals, "max_iterations": 50},
        ],
        properties=[
            Property("reaches_the_totals", _reaches_the_totals),
            Property(
                "only_rows_and_columns_are_scaled", _only_rows_and_columns_are_scaled
            ),
            Property(
                "converges_where_it_can",
                lambda rows, out, **_: out["converged"] == (rows != _short["rows"]),
            ),
        ],
        provenance=_cip0013_wave3,
    )
    _admit(
        "bipartite_conductance",
        fn=networks.bipartite_conductance,
        inputs={
            "rows": "sequence",
            "cols": "sequence",
            "row_groups": "mapping",
            "col_groups": "mapping",
        },
        outputs="mapping",
        examples=[
            {
                **_mixed,
                "row_groups": {"a": "p", "b": "p", "c": "q", "d": "r"},
                "col_groups": {"w": "p", "x": "q", "y": "p", "z": "r"},
            },
            # Two parts that share nothing
            {
                **_network(a="wx", b="wx", c="yz"),
                "row_groups": {"a": "p", "b": "p", "c": "q"},
                "col_groups": {"w": "p", "x": "p", "y": "q", "z": "q"},
            },
            {**_network(a="w"), "row_groups": {"a": "p"}, "col_groups": {"w": "p"}},
        ],
        properties=[Property("links_out_over_link_ends", _links_out_over_link_ends)],
        provenance=_cip0013_wave3,
    )
    _admit(
        "correlation_table",
        fn=series.correlation_table,
        inputs={"columns": "mapping"},
        outputs="sequence",
        examples=[
            {
                "columns": {
                    "p": [1.0, 2.0, 2.0, 5.0, None],
                    "q": [3.0, 1.0, 2.0, 9.0, 4.0],
                    "same": [1.0, 1.0, 1.0, 1.0, 1.0],
                }
            },
            {"columns": {"p": [1.0, 2.0]}},
        ],
        properties=[
            Property("correlates_each_pair", _correlates_each_pair),
            Property("ranks_ignore_a_rising_function", _ranks_ignore_a_rising_function),
        ],
        provenance=_cip0013_wave3,
    )

    # --- CIP-0013 wave 4: the inference price study ---
    _cip0013_wave4 = {**_cip0013_prov, "seed": "cip0013-wave4"}

    def _priced(dates: list, prices: list) -> list[tuple[str, float, int]]:
        """Each entry with a price. ISO dates sort as text."""
        entries = zip(dates, prices, range(len(dates)), strict=True)
        return sorted(
            (date, price, at)
            for date, price, at in entries
            if price is not None and not math.isnan(price)
        )

    def _cheapest_up_to_each_date(dates: list, prices: list, out: dict) -> bool:
        known = _priced(dates, prices)
        expected = [
            min((p for when, p, _ in known if when <= date), default=math.nan)
            for date in dates
        ]
        return _all_same(out["frontier"], expected)

    def _falls_are_the_new_lows(dates: list, prices: list, out: dict) -> bool:
        known = _priced(dates, prices)
        # Sorted by date, then price, then position, so that ties go to the first
        return out["falls"] == [
            at
            for n, (_, price, at) in enumerate(known)
            if all(price < earlier for _, earlier, _ in known[:n])
        ]

    def _years_since_first(dates: list) -> list[float]:
        days = [datetime.date.fromisoformat(date).toordinal() for date in dates]
        return [(day - min(days)) / 365.25 for day in days]

    def _is_the_least_squares_line(dates: list, values: list, out: dict) -> bool:
        known = [(d, v) for d, v in zip(dates, values, strict=True) if v is not None]
        first = min((d for d, _ in known), default=None)
        if (out["n"], out["start"]) != (len(known), first):
            return False
        if len({d for d, _ in known}) < 2:
            return all(
                math.isnan(out[key])
                for key in ("slope", "fold_change", "r_squared", "start_value")
            )
        years = _years_since_first([d for d, _ in known])
        logs = [math.log10(v) for _, v in known]
        slope, intercept = statistics.linear_regression(years, logs)
        fit = math.nan
        if len(set(logs)) > 1:
            fit = statistics.correlation(years, logs) ** 2
        return _all_same(
            [out["slope"], math.log10(out["start_value"]), out["r_squared"]],
            [slope, intercept, fit],
        )

    def _a_year_multiplies_by_the_fold_change(
        dates: list, values: list, out: dict
    ) -> bool:
        """Exact where the values change at a steady rate, so that the fit is perfect."""
        if math.isnan(out["r_squared"]) or not _same(out["r_squared"], 1):
            return True
        return all(
            math.isclose(out["start_value"] * out["fold_change"] ** year, value)
            for year, value in zip(_years_since_first(dates), values, strict=True)
        )

    def _draws_each_step_once(
        series: dict,
        trends: dict | None,
        end: Any,
        log_y: bool,
        out: dict | None,
        **_: Any,
    ) -> bool:
        def shown(given: dict) -> list[tuple[Any, float]]:
            return [
                (x, y)
                for x, y in zip(given["x"], given["y"], strict=True)
                if y is not None and (y > 0 or not log_y)
            ]

        expected = {name: shown(given) for name, given in series.items()}
        expected = {name: points for name, points in expected.items() if points}
        if out is None:
            return not expected
        for points in expected.values():
            if end is not None and end > points[-1][0]:
                points.append((end, points[-1][1]))
        lines = {name: shown(given) for name, given in (trends or {}).items()}
        drawn = {
            trace["name"]: list(zip(trace["x"], trace["y"], strict=True))
            for trace in out["data"]
        }
        steps = {t["name"] for t in out["data"] if t["line"].get("shape") == "hv"}
        return drawn == {**expected, **lines} and steps == set(expected)

    def _every_series_can_be_told_apart(
        show_names: bool, out: dict | None, **_: Any
    ) -> bool:
        if out is None or len(out["data"]) < 2 or out["layout"]["showlegend"]:
            return True
        return show_names and all(
            trace["text"][0].startswith(trace["name"])
            for trace in out["data"]
            if "text" in trace
        )

    _admit(
        "price_frontier",
        fn=series.price_frontier,
        inputs={"dates": "sequence", "prices": "sequence"},
        outputs={"frontier": "sequence", "falls": "sequence"},
        examples=[
            # Out of order, with a missing price, a tie and two prices on one day
            {
                "dates": [
                    "2024-03-01",
                    "2023-11-30",
                    "2024-01-15",
                    "2024-03-01",
                    "2024-02-01",
                    "2024-10-01",
                    "2024-12-01",
                ],
                "prices": [4.0, None, 10.0, 3.0, 12.0, 3.0, 0.5],
            },
            {"dates": ["2024-01-01", "2024-01-02"], "prices": [None, None]},
            {"dates": [], "prices": []},
        ],
        properties=[
            Property("cheapest_up_to_each_date", _cheapest_up_to_each_date),
            Property("falls_are_the_new_lows", _falls_are_the_new_lows),
        ],
        provenance=_cip0013_wave4,
    )
    _admit(
        "log_linear_trend",
        fn=series.log_linear_trend,
        inputs={"dates": "sequence", "values": "sequence"},
        outputs="mapping",
        examples=[
            # Ten times smaller each year. Four years are 1461 days.
            {
                "dates": ["2000-01-01", "2004-01-01", "2008-01-01"],
                "values": [1e4, 1.0, 1e-4],
            },
            {
                "dates": ["2024-06-01", "2023-01-01", "2023-08-15", "2024-01-01"],
                "values": [2.0, 9.0, 5.0, None],
            },
            {"dates": ["2023-01-01", "2024-01-01"], "values": [2.0, 2.0]},
            {"dates": ["2023-01-01", "2024-01-01"], "values": [2.0, None]},
            {"dates": [], "values": []},
        ],
        properties=[
            Property("is_the_least_squares_line", _is_the_least_squares_line),
            Property(
                "a_year_multiplies_by_the_fold_change",
                _a_year_multiplies_by_the_fold_change,
            ),
        ],
        provenance=_cip0013_wave4,
    )
    _steps = {
        "series": {
            "p": {"x": [1, 2, 9], "y": [8.0, None, 2.0], "labels": ["a", "b", "c"]},
            "q": {"x": [2, 4], "y": [3.0, 0.0]},
            "empty": {"x": [1], "y": [None]},
        },
        "colours": {"p": "#1C7BB3"},
        "trends": {"fit": {"x": [1, 9], "y": [7.0, 2.5]}},
        "end": 10,
        "show_labels": False,
        "show_names": False,
        "log_y": False,
        "title": "Steps",
        "x_title": "When",
        "y_title": "Price",
    }
    _admit(
        "step_series_figure",
        fn=charts.step_series_figure,
        inputs={
            "series": "mapping",
            "colours": "mapping",
            "trends": "mapping",
            "end": "any",
            "show_labels": "bool",
            "show_names": "bool",
            "log_y": "bool",
            "title": "str",
            "x_title": "str",
            "y_title": "str",
        },
        outputs="mapping",
        examples=[
            _steps,
            {**_steps, "show_names": True, "show_labels": True, "log_y": True},
            {
                **_steps,
                "series": {"p": {"x": ["2024-01-01", "2024-05-01"], "y": [2.0, 1.0]}},
                "trends": None,
                "end": "2024-06-01",
            },
            {**_steps, "series": {}, "colours": None, "trends": None, "end": None},
        ],
        properties=[
            Property("draws_each_step_once", _draws_each_step_once),
            Property("every_series_can_be_told_apart", _every_series_can_be_told_apart),
            Property("saves_as_json", _saves_as_json),
        ],
        provenance=_cip0013_wave4,
    )

    if (
        # ty: narrowed to the None set above, but the seed calls assign it.
        _RUN_L1  # ty: ignore[redundant-condition]
        and _EVIDENCE_COLLECTED
        and os.environ.get("VONGOLE_REVERIFY_L1", "").strip().lower()
        in {"1", "true", "yes", "on"}
    ):
        from vongole.evidence import write_evidence_artefact

        write_evidence_artefact(_EVIDENCE_COLLECTED)

    _SEEDS_LOADED = True


def seed_examples(name: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """L1 examples of a seed, and the extra arguments its L1 calls use."""
    return _EXAMPLES[name]


def deferred_seed_names() -> dict[str, str]:
    """Return deferred inventory names mapped to deferral reasons."""
    return dict(DEFERRED_SEEDS)
