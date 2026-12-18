"""CIP-0008: phrase-dict embed contract and phrase-list merge."""

from __future__ import annotations

import numpy as np
import pytest

from vongole.functions import llm, phrases
from vongole.registry import get_registry
from vongole.seeds import CIP0008_SEEDS, load_seeds


@pytest.fixture(scope="module", autouse=True)
def _seeds():
    load_seeds()


class StubEmbed:
    """Deterministic embedder that counts calls."""

    def __init__(self, dim: int = 4):
        self.calls: list[list[str]] = []
        self.dim = dim

    def __call__(self, texts, model=None, **_):
        self.calls.append(list(texts))
        return [
            [float(len(t) + j) for j in range(self.dim)] for t in texts
        ]


def _phrases():
    return [
        {"phrase": "battery life", "phrase_id": "u:concern:0", "kind": "concern", "doc_id": "d"},
        {"phrase": "fast charging", "phrase_id": "u:benefit:0", "kind": "benefit", "doc_id": "d"},
    ]


@pytest.mark.parametrize(
    "name", sorted(CIP0008_SEEDS | {"llm_embed_extraction_phrases"})
)
def test_admitted_l1(name):
    assert get_registry()[name].highest_evidence_level() == "L1"


def test_embed_attaches_unit_vectors_and_preserves_keys():
    stub = StubEmbed()
    src = _phrases()
    out = phrases.llm_embed_extraction_phrases(src, embed=stub)
    assert len(out) == 2
    for o, i in zip(out, src):
        assert set(i) <= set(o)
        assert np.linalg.norm(o["embedding"]) == pytest.approx(1.0)
    assert "embedding" not in src[0]  # input not mutated
    assert len(stub.calls) == 1  # one request per row


def test_embed_accepts_ndarray_from_parquet():
    arr = np.empty(2, dtype=object)
    arr[0], arr[1] = _phrases()
    out = phrases.llm_embed_extraction_phrases(arr, embed=StubEmbed())
    assert [bool(o.get("embedding")) for o in out] == [True, True]


@pytest.mark.parametrize("empty", [None, float("nan"), "", [], np.nan, "not-a-list"])
def test_embed_missing_or_empty_is_noop(empty):
    stub = StubEmbed()
    assert phrases.llm_embed_extraction_phrases(empty, embed=stub) == []
    assert stub.calls == []


def test_embed_blank_items_are_not_sent_and_stay_unembedded():
    stub = StubEmbed()
    out = phrases.llm_embed_extraction_phrases(
        [{"phrase": "  ", "phrase_id": "a"}, {"phrase": "real text", "phrase_id": "b"}],
        embed=stub,
    )
    assert stub.calls == [["real text"]]
    assert "embedding" not in out[0] and "embedding" in out[1]


def test_embed_l2_normalise_switch():
    raw = phrases.llm_embed_extraction_phrases(
        _phrases(), embed=StubEmbed(), l2_normalise=False
    )
    assert np.linalg.norm(raw[0]["embedding"]) > 1.5


@pytest.mark.parametrize("dim", [None, float("nan"), "null"])
def test_embed_pca_missing_forms_mean_no_reduction(dim):
    out = phrases.llm_embed_extraction_phrases(
        _phrases(), embed=StubEmbed(dim=4), pca_dim=dim
    )
    assert len(out[0]["embedding"]) == 4


def test_embed_pca_reduces_when_several_phrases():
    items = [{"phrase": w * (k + 1)} for k, w in enumerate("abc")]
    out = phrases.llm_embed_extraction_phrases(
        items, embed=StubEmbed(dim=4), pca_dim=2
    )
    assert len(out[0]["embedding"]) == 2


def test_embed_pca_skipped_for_single_phrase():
    out = phrases.llm_embed_extraction_phrases(
        [{"phrase": "only one"}], embed=StubEmbed(dim=4), pca_dim=2
    )
    assert len(out[0]["embedding"]) == 4


def test_llm_module_reexports_embed_lazily():
    assert llm.llm_embed_extraction_phrases is phrases.llm_embed_extraction_phrases


def test_merge_keywords_and_order():
    c = [{"phrase": "c0", "phrase_id": "u:concern:0"}]
    b = [{"phrase": "b0", "phrase_id": "u:benefit:0"}]
    out = phrases.merge_phrase_lists(concern_phrases=c, benefit_phrases=b)
    assert [o["phrase_id"] for o in out] == ["u:concern:0", "u:benefit:0"]
    out[0]["phrase"] = "changed"
    assert c[0]["phrase"] == "c0"  # items are copies


def test_merge_lists_then_keywords():
    out = phrases.merge_phrase_lists(
        [[{"phrase_id": "a"}], [{"phrase_id": "b"}]], extra=[{"phrase_id": "c"}]
    )
    assert [o["phrase_id"] for o in out] == ["a", "b", "c"]


def test_merge_handles_ndarray_and_missing():
    arr = np.empty(1, dtype=object)
    arr[0] = {"phrase": "x", "phrase_id": "a"}
    out = phrases.merge_phrase_lists(
        concern_phrases=arr, benefit_phrases=float("nan")
    )
    assert [o["phrase_id"] for o in out] == ["a"]
    assert phrases.merge_phrase_lists() == []


def test_merge_duplicate_phrase_id_raises():
    with pytest.raises(ValueError, match="duplicate phrase_id"):
        phrases.merge_phrase_lists(
            concern_phrases=[{"phrase_id": "x"}],
            benefit_phrases=[{"phrase_id": "x"}],
        )
