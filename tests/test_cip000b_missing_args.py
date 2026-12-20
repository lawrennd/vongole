"""CIP-000B: missing stored values fall back to defaults on typed scalar inputs."""

from __future__ import annotations

import inspect
import math
from typing import Any

import numpy as np
import pytest

from vongole.registry import (
    Property,
    Spec,
    _is_missing_scalar,
    admitted_compute_entries,
    clear_registry,
    get_registry,
    register_component,
)
from vongole.seeds import load_seeds


@pytest.fixture(autouse=True)
def _clean_registry(monkeypatch):
    import vongole.seeds as seeds_mod

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    clear_registry()
    seeds_mod._SEEDS_LOADED = False
    yield
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


def _allow(fn):
    fn.__module__ = "vongole.functions._test_cip000b"
    return fn


def _emitted_map(minimum_level: str = "L0") -> dict[str, Any]:
    return {
        entry["name"]: entry["function"]
        for entry in admitted_compute_entries(minimum_level=minimum_level)
    }


@pytest.mark.parametrize(
    "missing",
    [
        None,
        "",
        float("nan"),
        np.nan,
        np.float32("nan"),
        np.float64("nan"),
    ],
)
def test_is_missing_scalar_true(missing):
    assert _is_missing_scalar(missing) is True


def test_is_missing_scalar_pandas_na():
    pd = pytest.importorskip("pandas")
    assert _is_missing_scalar(pd.NA) is True
    assert _is_missing_scalar(pd.NaT) is False
    assert _is_missing_scalar(pd.Series([np.nan])) is False


@pytest.mark.parametrize(
    "present",
    [
        0,
        1,
        -1,
        False,
        True,
        0.0,
        -0.0,
        1.5,
        float("inf"),
        float("-inf"),
        " ",
        "0",
        "false",
        "nan",
        b"",
        [],
        (),
        {},
        set(),
        np.array([]),
        np.array([np.nan]),
        np.array(np.nan),
        np.int64(0),
        np.bool_(False),
    ],
)
def test_is_missing_scalar_false(present):
    assert _is_missing_scalar(present) is False


def test_omits_missing_for_scalar_default():
    @_allow
    def take_n(n: int = 64) -> int:
        return n

    register_component(
        "take_n",
        spec=Spec(inputs={"n": "int"}, outputs="int", effect="pure"),
        implementation=take_n,
    )
    emitted = _emitted_map()["take_n"]

    for missing in (None, "", float("nan"), np.nan, np.float32("nan")):
        assert emitted(n=missing) == 64

    pd = pytest.importorskip("pandas")
    assert emitted(n=pd.NA) == 64

    # Direct Python call to registered callable is untouched.
    raw = get_registry()["take_n"].primary().callable
    assert raw(n=None) is None


def test_present_values_pass_through():
    @_allow
    def echo_scalars(
        n: int = 64,
        rate: float = 0.5,
        flag: bool = True,
    ) -> tuple[Any, Any, Any]:
        return (n, rate, flag)

    register_component(
        "echo_scalars",
        spec=Spec(
            inputs={"n": "int", "rate": "float", "flag": "bool"},
            outputs="sequence",
            effect="pure",
        ),
        implementation=echo_scalars,
    )
    emitted = _emitted_map()["echo_scalars"]
    assert emitted(n=0, rate=0.0, flag=False) == (0, 0.0, False)
    assert emitted(n="64", rate="0.25", flag="false") == ("64", "0.25", "false")


def test_type_aliases_and_keyword_only_defaults():
    @_allow
    def aliased(
        a: int = 3,
        b: float = 1.25,
        *,
        c: bool = False,
    ) -> tuple[int, float, bool]:
        return (a, b, c)

    register_component(
        "aliased",
        spec=Spec(
            inputs={"a": " integer ", "b": "NUMBER", "c": "Boolean"},
            outputs="sequence",
            effect="pure",
        ),
        implementation=aliased,
    )
    emitted = _emitted_map()["aliased"]
    assert emitted(a=np.nan, b="", c=None) == (3, 1.25, False)


def test_required_str_and_container_inputs_untouched():
    @_allow
    def mixed(
        req: int,
        opt: int = 64,
        label: str = "default",
        items: Any = ("fallback",),
        arr: Any = None,
        cfg: Any = None,
    ) -> dict[str, Any]:
        return {
            "req": req,
            "opt": opt,
            "label": label,
            "items": items,
            "arr": arr,
            "cfg": cfg,
        }

    register_component(
        "mixed",
        spec=Spec(
            inputs={
                "req": "int",
                "opt": "int",
                "label": "str",
                "items": "sequence",
                "arr": "matrix",
                "cfg": "mapping",
            },
            outputs="mapping",
            effect="pure",
        ),
        implementation=mixed,
    )
    emitted = _emitted_map()["mixed"]
    empty_arr = np.array([])
    out = emitted(
        req=float("nan"),
        opt=float("nan"),
        label="",
        items=[],
        arr=empty_arr,
        cfg={},
    )
    assert math.isnan(out["req"])
    assert out["opt"] == 64
    assert out["label"] == ""
    assert out["items"] == []
    assert out["arr"] is empty_arr
    assert out["cfg"] == {}

    out_none = emitted(req=None, opt=None, label=None, items=None, arr=None, cfg=None)
    assert out_none["req"] is None
    assert out_none["opt"] == 64
    assert out_none["label"] is None


def test_introspection_and_skip_when_unneeded():
    @_allow
    def guarded_fn(x: int, n: int = 64) -> int:
        """Guarded docstring."""
        return x + n

    @_allow
    def unguarded_fn(x: int, label: str = "a") -> str:
        return f"{label}:{x}"

    @_allow
    def var_kw_only(**kwargs: Any) -> Any:
        return kwargs.get("seed", "unset")

    register_component(
        "guarded_fn",
        spec=Spec(
            inputs={"x": "int", "n": "int"},
            outputs="int",
            effect="pure",
            properties=[Property("sum", lambda x, n, out: out == x + n)],
        ),
        implementation=guarded_fn,
        examples=[{"x": 1, "n": 2}],
    )
    register_component(
        "unguarded_fn",
        spec=Spec(
            inputs={"x": "int", "label": "str"},
            outputs="str",
            effect="pure",
        ),
        implementation=unguarded_fn,
    )
    register_component(
        "var_kw_only",
        spec=Spec(inputs={"seed": "int"}, outputs="any", effect="pure"),
        implementation=var_kw_only,
    )

    emitted = _emitted_map()
    assert emitted["guarded_fn"] is not guarded_fn
    assert emitted["guarded_fn"].__wrapped__ is guarded_fn
    assert emitted["guarded_fn"].__name__ == "guarded_fn"
    assert emitted["guarded_fn"].__doc__ == "Guarded docstring."
    assert inspect.signature(emitted["guarded_fn"]) == inspect.signature(guarded_fn)
    assert get_registry()["guarded_fn"].primary().callable is guarded_fn

    # Entries with no scalar Spec.inputs carrying named defaults are not wrapped.
    assert emitted["unguarded_fn"] is unguarded_fn
    assert emitted["var_kw_only"] is var_kw_only
    assert math.isnan(emitted["var_kw_only"](seed=float("nan")))


def test_audit_cases_text_summarizer_and_augmentcurrency():
    load_seeds()
    emitted = _emitted_map(minimum_level="L1")

    text = "Alpha sentence here. Beta sentence follows. Gamma sentence ends."
    assert emitted["text_summarizer"](text=text, fraction=float("nan")) == emitted[
        "text_summarizer"
    ](text=text)

    assert emitted["augmentcurrency"](amount=1234, sf=float("nan")) == "1,234"
    # Required ``amount`` has no default, so NaN passes through and formats as "nan".
    assert emitted["augmentcurrency"](amount=float("nan"), sf=float("nan")) == "nan"

    # Required numeric operands stay unwrapped and propagate NaN.
    raw_add = get_registry()["add"].primary().callable
    assert emitted["add"] is raw_add
    assert math.isnan(emitted["add"](a=float("nan"), b=1.0))


@pytest.mark.skipif(
    __import__("importlib").util.find_spec("sklearn") is None,
    reason="scikit-learn not installed ([grain] extra)",
)
def test_audit_cases_grain_and_vq_nan_knobs():
    load_seeds()
    emitted = _emitted_map(minimum_level="L1")

    rng = np.random.default_rng(0)
    emb = rng.normal(size=(12, 4)).tolist()
    phrases = [f"p{i}" for i in range(12)]

    vq_out = emitted["subject_vq_fit"](
        embeddings=emb,
        phrases=phrases,
        n_vq=float("nan"),
        seed=float("nan"),
        force_refit=float("nan"),
    )
    assert vq_out["n_vq"] == 12  # min(default 64, n=12)

    fit_out = emitted["subject_grain_fit"](
        embeddings=emb,
        phrases=phrases,
        cluster_method="kmeans",
        n_clusters=float("nan"),
        seed=float("nan"),
        force_refit=float("nan"),
    )
    assert len(fit_out["topic_keys"]) == 8

    seed_out = emitted["subject_grain_seed_fit"](
        embeddings=emb,
        phrases=phrases,
        k=float("nan"),
        seed=float("nan"),
        force_refit=float("nan"),
    )
    assert len(seed_out["topic_keys"]) == 1

    prop_out = emitted["subject_grain_propose_split"](
        embeddings=emb,
        responsibilities=seed_out["responsibilities"],
        focus_topic=seed_out["focus_topic"],
        sigma2=float("nan"),
        seed=float("nan"),
        n_children=float("nan"),
    )
    assert prop_out["pending_proposal"] is not None


def test_end_to_end_vongole_compute_stored_nan_uses_default():
    pytest.importorskip("lynguine.assess.compute")
    pd = pytest.importorskip("pandas")
    from lynguine.assess.data import CustomDataFrame

    from vongole import Compute

    @_allow
    def bucket_count(n: int = 64) -> int:
        return int(n)

    load_seeds()
    register_component(
        "bucket_count",
        spec=Spec(
            inputs={"n": "int"},
            outputs="int",
            effect="pure",
            properties=[Property("matches", lambda n, out: out == int(n))],
        ),
        implementation=bucket_count,
        examples=[{"n": 8}],
    )

    frame = CustomDataFrame(
        data=pd.DataFrame(
            {"n": [np.nan, 16.0], "out": [None, None]},
            index=["empty_row", "set_row"],
        ),
        colspecs="cache",
    )
    engine = Compute({"compute": []}, compute_profile="restricted")
    op = {
        "compute": {
            "function": "bucket_count",
            "field": "out",
            "refresh": True,
            "row_args": {"n": "n"},
        }
    }

    frame.set_index("empty_row")
    engine.run(frame, op)
    assert frame.get_value_column("out") == 64

    frame.set_index("set_row")
    engine.run(frame, op)
    assert frame.get_value_column("out") == 16


def test_cooperates_with_lynguine_cip001f_coercion():
    lynguine_compute = pytest.importorskip("lynguine.assess.compute")
    if not hasattr(lynguine_compute, "_coerce_compute_arg"):
        pytest.skip("installed lynguine predates CIP-001F coercion")
    pd = pytest.importorskip("pandas")
    from lynguine.assess.data import CustomDataFrame

    from vongole import Compute

    @_allow
    def combine_knobs(n: int = 64, k: int = 2) -> tuple[int, int]:
        assert isinstance(n, int) and isinstance(k, int)
        return (n, k)

    load_seeds()
    register_component(
        "combine_knobs",
        spec=Spec(
            inputs={"n": "int", "k": "int"},
            outputs="sequence",
            effect="pure",
            properties=[Property("pair", lambda n, k, out: out == (n, k))],
        ),
        implementation=combine_knobs,
        examples=[{"n": 4, "k": 2}],
    )

    frame = CustomDataFrame(
        data=pd.DataFrame(
            {"n": [np.nan], "k": ["7"], "out": [None]},
            index=["row0"],
        ),
        colspecs="cache",
    )
    engine = Compute({"compute": []}, compute_profile="restricted")
    engine.run(
        frame,
        {
            "compute": {
                "function": "combine_knobs",
                "field": "out",
                "refresh": True,
                "row_args": {"n": "n", "k": "k"},
            }
        },
    )
    assert frame.get_value_column("out") == (64, 7)


EXPECTED_V2_SCALAR_KNOBS: dict[str, dict[str, str]] = {
    "subject_vq_fit": {
        "n_vq": "int",
        "seed": "int",
        "force_refit": "bool",
        "kmeans_n_init": "int",
        "kmeans_max_iter": "int",
    },
    "subject_grain_fit": {
        "n_clusters": "int",
        "force_refit": "bool",
        "seed": "int",
        "sigma2": "float",
        "em_accept": "int",
        "kmeans_n_init": "int",
        "kmeans_max_iter": "int",
    },
    "subject_grain_seed_fit": {
        "k": "int",
        "force_refit": "bool",
        "seed": "int",
        "sigma2": "float",
        "em_accept": "int",
    },
    "subject_grain_propose_split": {
        "sigma2": "float",
        "em_accept": "int",
        "seed": "int",
        "n_children": "int",
    },
    "subject_grain_undo_split": {
        "sigma2": "float",
    },
    "subject_grain_reset": {
        "n_clusters": "int",
        "sigma2": "float",
        "em_accept": "int",
        "seed": "int",
        "kmeans_n_init": "int",
        "kmeans_max_iter": "int",
    },
    "llm_extract_phrases": {
        "min_words": "int",
        "max_words": "int",
        "max_items": "int",
        "quote_support_threshold": "float",
    },
    "llm_embed_extraction_phrases": {
        "l2_normalise": "bool",
        "pca_dim": "int",
    },
    "run_format_share_compare": {
        "min_mass": "float",
        "n_boot": "int",
        "seed": "int",
        "min_gap": "float",
    },
    "run_basis_share_compare": {
        "n_boot": "int",
        "seed": "int",
        "min_gap": "float",
    },
    "run_document_distance_analysis": {
        "min_mass": "float",
        "n_perm": "int",
        "seed": "int",
    },
    "run_rebuild_speaker_turns": {
        "labelled_min_share": "float",
        "treat_speaker_1_as_facilitator": "bool",
    },
    "run_kind_reconstruction": {
        "n_folds": "int",
        "seed": "int",
        "ngram_min": "int",
        "ngram_max": "int",
        "min_df": "int",
        "max_features": "int",
        "C": "float",
        "verified_only": "bool",
    },
}


def test_declared_page_knobs_spec_versions_and_evidence():
    from vongole.evidence import load_evidence_artefact

    load_seeds()
    reg = get_registry()
    artefact = load_evidence_artefact()
    assert artefact is not None
    components = artefact["components"]

    for name, expected_knobs in EXPECTED_V2_SCALAR_KNOBS.items():
        spec = reg[name].spec
        assert int(spec.version) >= 2, f"{name} expected spec.version >= '2'"
        for knob, expected_type in expected_knobs.items():
            assert spec.inputs.get(knob) == expected_type, (
                f"{name}.inputs[{knob!r}] == {spec.inputs.get(knob)!r}, "
                f"expected {expected_type!r}"
            )
        rec = components[name]
        assert rec["spec_version"] == spec.version, (
            f"{name} evidence spec_version != {spec.version!r}"
        )
        assert any(
            g["gate_id"] == "spec-signature"
            and g["artefact"] == f"spec@{spec.version}"
            for g in rec["gates"]
        )

    # Literal-only or unused knobs from the initial draft were deliberately omitted.
    assert "k" not in reg["subject_grain_fit"].spec.inputs
    assert "mass_threshold" not in reg["subject_grain_propose_split"].spec.inputs
    assert "min_mass" not in reg["run_basis_share_compare"].spec.inputs
    assert "n_components" not in reg["run_document_distance_analysis"].spec.inputs


@pytest.mark.skipif(
    __import__("importlib").util.find_spec("sklearn") is None,
    reason="scikit-learn not installed ([grain] extra)",
)
def test_declared_grain_and_vq_page_knobs_nan_fallback():
    load_seeds()
    emitted = _emitted_map(minimum_level="L1")
    nan = float("nan")

    rng = np.random.default_rng(1)
    emb = rng.normal(size=(12, 4)).tolist()
    phrases = [f"p{i}" for i in range(12)]

    vq_nan = emitted["subject_vq_fit"](
        embeddings=emb,
        phrases=phrases,
        n_vq=4,
        seed=nan,
        force_refit=True,
        kmeans_n_init=nan,
        kmeans_max_iter=nan,
    )
    vq_def = emitted["subject_vq_fit"](
        embeddings=emb,
        phrases=phrases,
        n_vq=4,
        force_refit=True,
    )
    assert vq_nan["cluster_ids"] == vq_def["cluster_ids"]

    fit_mppca_nan = emitted["subject_grain_fit"](
        embeddings=emb,
        phrases=phrases,
        cluster_method="mppca",
        n_clusters=nan,
        force_refit=True,
        seed=nan,
        sigma2=nan,
        em_accept=nan,
        kmeans_n_init=nan,
        kmeans_max_iter=nan,
    )
    assert len(fit_mppca_nan["topic_keys"]) == 1

    seed_nan = emitted["subject_grain_seed_fit"](
        embeddings=emb,
        phrases=phrases,
        k=1,
        force_refit=True,
        seed=nan,
        sigma2=nan,
        em_accept=nan,
    )
    assert len(seed_nan["topic_keys"]) == 1

    prop_nan = emitted["subject_grain_propose_split"](
        embeddings=emb,
        responsibilities=seed_nan["responsibilities"],
        focus_topic=seed_nan["focus_topic"],
        sigma2=nan,
        em_accept=nan,
        seed=nan,
        n_children=nan,
    )
    assert prop_nan["pending_proposal"] is not None

    sentinel_uq = {"T0": {"preserved": True}}
    undo_nan = emitted["subject_grain_undo_split"](
        split_undo={
            "topic_keys": ["T0"],
            "responsibilities": [[1.0] for _ in range(12)],
            "focus_topic": "T0",
            "topic_labels": {"T0": "Topic 0"},
            "topic_parent": {"T0": None},
            "uq_by_topic": sentinel_uq,
            "uq_spec": {"kept": 1},
        },
        embeddings=emb,
        phrases=phrases,
        sigma2=nan,
    )
    # Missing sigma2 falls back to None, preserving split_undo["uq_by_topic"]
    # instead of feeding NaN into topic_local_planes.
    assert undo_nan["uq_by_topic"] == sentinel_uq

    for method, expected_topics in (("mppca", 1), ("kmeans", 8)):
        reset_nan = emitted["subject_grain_reset"](
            embeddings=emb,
            phrases=phrases,
            cluster_method=method,
            n_clusters=nan,
            sigma2=nan,
            em_accept=nan,
            seed=nan,
            kmeans_n_init=nan,
            kmeans_max_iter=nan,
        )
        assert len(reset_nan["topic_keys"]) == expected_topics
        assert reset_nan["pending_proposal"] is None


def test_declared_analysis_and_phrase_page_knobs_nan_fallback():
    load_seeds()
    emitted = _emitted_map(minimum_level="L1")
    nan = float("nan")

    # 1. llm_extract_phrases
    def _extract_stub(prompt: str, **_: Any) -> str:
        if "concern" in prompt:
            return "- battery life worries people"
        return "NONE"

    ext_nan = emitted["llm_extract_phrases"](
        text="People said battery life worries people at home.",
        prompt_template="Extract {{ kind }}:\n<<TEXT>>\nOr {{ sentinel }}.",
        kinds=["concern"],
        min_words=nan,
        max_words=nan,
        max_items=nan,
        quote_support_threshold=nan,
        complete=_extract_stub,
    )
    ext_def = emitted["llm_extract_phrases"](
        text="People said battery life worries people at home.",
        prompt_template="Extract {{ kind }}:\n<<TEXT>>\nOr {{ sentinel }}.",
        kinds=["concern"],
        complete=_extract_stub,
    )
    assert ext_nan == ext_def

    # 2. llm_embed_extraction_phrases
    def _embed_stub(texts: list[str], **_: Any) -> list[list[float]]:
        return [[3.0, 4.0, 0.0] for _ in texts]

    items = [
        {"phrase": "battery life", "phrase_id": "u:0"},
        {"phrase": "fast charging", "phrase_id": "u:1"},
    ]
    emb_nan = emitted["llm_embed_extraction_phrases"](
        extraction_phrases=items,
        l2_normalise=nan,
        pca_dim=nan,
        embed=_embed_stub,
    )
    emb_def = emitted["llm_embed_extraction_phrases"](
        extraction_phrases=items,
        embed=_embed_stub,
    )
    assert emb_nan == emb_def
    assert math.isclose(np.linalg.norm(emb_nan[0]["embedding"]), 1.0)

    # 3. run_format_share_compare
    fsc_nan = emitted["run_format_share_compare"](
        doc_ids=["d1", "d1", "d2", "d2"],
        responsibilities=[[0.9, 0.1], [0.8, 0.2], [0.2, 0.8], [0.1, 0.9]],
        formats=["workshop", "workshop", "chatbot", "chatbot"],
        min_mass=nan,
        n_boot=nan,
        seed=nan,
        min_gap=nan,
    )
    fsc_def = emitted["run_format_share_compare"](
        doc_ids=["d1", "d1", "d2", "d2"],
        responsibilities=[[0.9, 0.1], [0.8, 0.2], [0.2, 0.8], [0.1, 0.9]],
        formats=["workshop", "workshop", "chatbot", "chatbot"],
    )
    assert fsc_nan[:3] == fsc_def[:3]

    # 4. run_basis_share_compare
    bsc_nan = emitted["run_basis_share_compare"](
        bases=["personal_experience", "principle", "personal_experience", "principle"],
        formats=["workshop", "workshop", "chatbot", "chatbot"],
        doc_ids=["d1", "d1", "d2", "d2"],
        n_boot=nan,
        seed=nan,
        min_gap=nan,
    )
    bsc_def = emitted["run_basis_share_compare"](
        bases=["personal_experience", "principle", "personal_experience", "principle"],
        formats=["workshop", "workshop", "chatbot", "chatbot"],
        doc_ids=["d1", "d1", "d2", "d2"],
    )
    assert bsc_nan[:3] == bsc_def[:3]

    # 5. run_document_distance_analysis
    dda_nan = emitted["run_document_distance_analysis"](
        embeddings=[[1.0, 0.0], [0.9, 0.1], [0.1, 0.9], [0.0, 1.0]],
        doc_ids=["d1", "d1", "d2", "d2"],
        responsibilities=[[0.9, 0.1], [0.8, 0.2], [0.2, 0.8], [0.1, 0.9]],
        min_mass=nan,
        n_perm=nan,
        seed=nan,
    )
    assert isinstance(dda_nan, tuple) and len(dda_nan) == 18

    # 6. run_rebuild_speaker_turns
    docs = [{"filename": "ws1.docx", "format": "workshop", "round": "spring"}]
    paras = {
        "ws1.docx": [
            "Speaker 1: Welcome everyone to the session.",
            "Speaker 2: I brought a story from home.",
        ]
    }
    turns_nan = emitted["run_rebuild_speaker_turns"](
        documents=docs,
        paragraphs_by_filename=paras,
        facilitator_names=[],
        labelled_min_share=nan,
        treat_speaker_1_as_facilitator=nan,
    )
    turns_def = emitted["run_rebuild_speaker_turns"](
        documents=docs,
        paragraphs_by_filename=paras,
        facilitator_names=[],
    )
    assert turns_nan == turns_def

    # 7. run_kind_reconstruction
    if __import__("importlib").util.find_spec("sklearn") is not None:
        phrases = [
            "battery drains fast",
            "charging speed helps",
            "battery life worry",
            "quick charge benefit",
            "low battery anxiety",
            "rapid charging great",
        ]
        kinds = ["concern", "benefit", "concern", "benefit", "concern", "benefit"]
        rk_nan = emitted["run_kind_reconstruction"](
            phrases=phrases,
            kinds=kinds,
            n_folds=nan,
            seed=nan,
            ngram_min=nan,
            ngram_max=nan,
            min_df=nan,
            max_features=nan,
            C=nan,
            verified_only=nan,
            model="logreg",
        )
        rk_def = emitted["run_kind_reconstruction"](
            phrases=phrases,
            kinds=kinds,
            model="logreg",
        )
        assert rk_nan[:4] == rk_def[:4]

