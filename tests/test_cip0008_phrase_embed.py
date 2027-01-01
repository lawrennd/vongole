"""CIP-0008: phrase-dict embed contract and phrase-list merge."""

from __future__ import annotations

import threading
import time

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
        return [[float(len(t) + j) for j in range(self.dim)] for t in texts]


def _phrases():
    return [
        {
            "phrase": "battery life",
            "phrase_id": "u:concern:0",
            "kind": "concern",
            "doc_id": "d",
        },
        {
            "phrase": "fast charging",
            "phrase_id": "u:benefit:0",
            "kind": "benefit",
            "doc_id": "d",
        },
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


@pytest.mark.parametrize("flag", [False, "false", "False", "0", "no", 0])
def test_embed_l2_normalise_false_forms(flag):
    raw = phrases.llm_embed_extraction_phrases(
        _phrases(), embed=StubEmbed(), l2_normalise=flag
    )
    assert np.linalg.norm(raw[0]["embedding"]) > 1.5


@pytest.mark.parametrize("flag", [None, float("nan"), "", "true", 1])
def test_embed_l2_normalise_missing_or_true_normalises(flag):
    out = phrases.llm_embed_extraction_phrases(
        _phrases(), embed=StubEmbed(), l2_normalise=flag
    )
    assert np.linalg.norm(out[0]["embedding"]) == pytest.approx(1.0)


def test_embed_drops_unknown_kwargs_and_forwards_dimensions():
    seen: list[dict] = []

    def stub(texts, model=None, **kw):
        seen.append(kw)
        return [[1.0, 2.0] for _ in texts]

    phrases.llm_embed_extraction_phrases(
        _phrases(), embed=stub, unit_id="u1", modle="typo", dimensions=256.0, user=None
    )
    assert seen == [{"dimensions": 256}]


def test_embed_pca_dim_float_string():
    items = [{"phrase": w * (k + 1)} for k, w in enumerate("abc")]
    out = phrases.llm_embed_extraction_phrases(
        items, embed=StubEmbed(dim=4), pca_dim="2.0"
    )
    assert len(out[0]["embedding"]) == 2


@pytest.mark.parametrize("dim", [None, float("nan"), "null"])
def test_embed_pca_missing_forms_mean_no_reduction(dim):
    out = phrases.llm_embed_extraction_phrases(
        _phrases(), embed=StubEmbed(dim=4), pca_dim=dim
    )
    assert len(out[0]["embedding"]) == 4


def test_embed_pca_reduces_when_several_phrases():
    items = [{"phrase": w * (k + 1)} for k, w in enumerate("abc")]
    out = phrases.llm_embed_extraction_phrases(items, embed=StubEmbed(dim=4), pca_dim=2)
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


def test_merge_positional_then_keywords():
    out = phrases.merge_phrase_lists(
        [{"phrase_id": "a"}], [{"phrase_id": "b"}], extra=[{"phrase_id": "c"}]
    )
    assert [o["phrase_id"] for o in out] == ["a", "b", "c"]


def test_merge_lists_keyword_is_sequence_of_lists():
    arr = np.empty(2, dtype=object)
    arr[0] = [{"phrase": "a", "phrase_id": "a"}]
    arr[1] = [{"phrase": "b", "phrase_id": "b"}]
    for lists in ([list(arr[0]), list(arr[1])], arr):
        out = phrases.merge_phrase_lists(lists=lists, extra=[{"phrase_id": "c"}])
        assert [o["phrase_id"] for o in out] == ["a", "b", "c"]
        assert all(isinstance(o["phrase"], str) for o in out[:2])


def test_merge_handles_ndarray_and_missing():
    arr = np.empty(1, dtype=object)
    arr[0] = {"phrase": "x", "phrase_id": "a"}
    out = phrases.merge_phrase_lists(concern_phrases=arr, benefit_phrases=float("nan"))
    assert [o["phrase_id"] for o in out] == ["a"]
    assert phrases.merge_phrase_lists() == []


def test_merge_duplicate_phrase_id_raises():
    with pytest.raises(ValueError, match="duplicate phrase_id"):
        phrases.merge_phrase_lists(
            concern_phrases=[{"phrase_id": "x"}],
            benefit_phrases=[{"phrase_id": "x"}],
        )


# --- bulk prefetch ------------------------------------------------------------


@pytest.fixture(autouse=False)
def _clean_cache():
    phrases.clear_embed_cache()
    yield
    phrases.clear_embed_cache()


def _columns():
    concern = [
        [{"phrase": "battery life"}, {"phrase": "heat"}],
        [{"phrase": "heat"}],
        None,
        [{"phrase": "  "}],
    ]
    benefit = [
        [{"phrase": "fast charging"}],
        [{"phrase": "battery life"}],
        [{"phrase": "cheap"}],
        [],
    ]
    return concern, benefit


def test_prefetch_matches_rowwise(_clean_cache):
    concern, benefit = _columns()
    row = [{"phrase": "battery life"}, {"phrase": "cheap"}]
    plain = phrases.llm_embed_extraction_phrases(row, embed=StubEmbed())
    phrases.clear_embed_cache()
    fetched = phrases.llm_embed_extraction_phrases(
        row,
        embed=StubEmbed(),
        prefetch_concern=concern,
        prefetch_benefit=benefit,
    )
    for a, b in zip(plain, fetched):
        assert np.allclose(a["embedding"], b["embedding"], atol=1e-6)


def test_prefetch_is_single_flight_under_concurrency(_clean_cache):
    concern, benefit = _columns()

    class SlowEmbed(StubEmbed):
        def __call__(self, texts, model=None, **_):
            time.sleep(0.05)
            return super().__call__(texts, model=model)

    stub = SlowEmbed()
    kw = dict(
        embed=stub,
        prefetch_concern=concern,
        prefetch_benefit=benefit,
        workers=1,
    )
    errors: list[BaseException] = []

    def worker():
        try:
            phrases.llm_embed_extraction_phrases([{"phrase": "heat"}], **kw)
        except BaseException as exc:  # noqa: BLE001 — collect for the parent thread
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    sent = [text for call in stub.calls for text in call]
    assert sorted(sent) == sorted({"battery life", "heat", "fast charging", "cheap"})


def test_prefetch_dedupes_and_batches(_clean_cache):
    concern, benefit = _columns()
    stub = StubEmbed()
    phrases.llm_embed_extraction_phrases(
        [{"phrase": "heat"}],
        embed=stub,
        prefetch_concern=concern,
        prefetch_benefit=benefit,
        batch_size=2,
        workers=2,
    )
    sent = [t for call in stub.calls for t in call]
    # unique non-blank texts: battery life, heat, fast charging, cheap
    assert sorted(sent) == sorted({"battery life", "heat", "fast charging", "cheap"})
    assert all(len(call) <= 2 for call in stub.calls)


def test_prefetched_rows_make_no_further_calls(_clean_cache):
    concern, benefit = _columns()
    stub = StubEmbed()
    kw = dict(embed=stub, prefetch_concern=concern, prefetch_benefit=benefit)
    phrases.llm_embed_extraction_phrases([{"phrase": "heat"}], **kw)
    n = len(stub.calls)
    for row in (
        [{"phrase": "cheap"}, {"phrase": "battery life"}],
        [{"phrase": "heat"}],
    ):
        out = phrases.llm_embed_extraction_phrases(row, **kw)
        assert all("embedding" in item for item in out)
    assert len(stub.calls) == n


def test_prefetch_only_fetches_missing_for_unlisted_text(_clean_cache):
    concern, benefit = _columns()
    stub = StubEmbed()
    kw = dict(embed=stub, prefetch_concern=concern, prefetch_benefit=benefit)
    phrases.llm_embed_extraction_phrases([{"phrase": "heat"}], **kw)
    n = len(stub.calls)
    out = phrases.llm_embed_extraction_phrases([{"phrase": "novel text"}], **kw)
    assert "embedding" in out[0]
    assert len(stub.calls) == n + 1 and stub.calls[-1] == ["novel text"]


def test_prefetch_cache_is_keyed_by_dimensions(_clean_cache):
    concern, benefit = _columns()
    stub = StubEmbed()
    kw = dict(embed=stub, prefetch_concern=concern, prefetch_benefit=benefit)
    phrases.llm_embed_extraction_phrases([{"phrase": "heat"}], dimensions=4, **kw)
    n = len(stub.calls)
    phrases.llm_embed_extraction_phrases([{"phrase": "heat"}], dimensions=2, **kw)
    assert len(stub.calls) > n  # different dimensions: no reuse of cached vectors


def test_no_prefetch_does_not_populate_cache(_clean_cache):
    phrases.llm_embed_extraction_phrases([{"phrase": "heat"}], embed=StubEmbed())
    assert not phrases._EMBED_CACHE


def test_prefetch_applies_pca_and_normalise_per_row(_clean_cache):
    concern, benefit = _columns()
    out = phrases.llm_embed_extraction_phrases(
        [{"phrase": "battery life"}, {"phrase": "cheap"}, {"phrase": "heat"}],
        embed=StubEmbed(dim=6),
        pca_dim=2,
        prefetch_concern=concern,
        prefetch_benefit=benefit,
    )
    assert all(len(item["embedding"]) == 2 for item in out)
    assert all(abs(np.linalg.norm(item["embedding"]) - 1.0) < 1e-6 for item in out)
