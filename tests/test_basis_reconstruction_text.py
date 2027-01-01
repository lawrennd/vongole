"""run_basis_reconstruction builds its text from quotes and unit texts."""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("sklearn")

from vongole.functions import verify

N = 12
PHRASES = [f" phrase{i % 3} point " for i in range(N)]
QUOTES = [f"quote{i % 4} words" if i else "" for i in range(N)]
UNITS = [f"unit{i % 5} text" for i in range(N)]
KINDS = ["personal_experience", "authority"] * (N // 2)
KWARGS = {"n_folds": 2, "min_df": 1, "max_features": 50, "verified_only": False}


@pytest.fixture
def seen(monkeypatch):
    """Texts that reach the shared reconstruction."""
    calls = []

    def record(phrases, kinds, **kwargs):
        calls.append((phrases, kwargs))
        return {}, [], [], [], "", 0

    monkeypatch.setattr(verify, "run_kind_reconstruction", record)
    return calls


@pytest.mark.parametrize(
    ("source", "first", "second"),
    [
        ("phrase", "phrase0 point", "phrase1 point"),
        ("quote", "phrase0 point", "quote1 words"),
        ("quote_and_phrase", "phrase0 point", "phrase1 point quote1 words"),
        ("phrase_and_quote", "phrase0 point", "phrase1 point quote1 words"),
        ("quote_and_unit", "unit0 text", "quote1 words unit1 text"),
        (" Quote ", "phrase0 point", "quote1 words"),
    ],
)
def test_text_source_chooses_the_text(seen, source, first, second):
    verify.run_basis_reconstruction(
        PHRASES, KINDS, quotes=QUOTES, unit_texts=UNITS, text_source=source
    )
    texts, kwargs = seen[0]
    assert len(texts) == N
    # The first row has an empty quote.
    assert texts[:2] == [first, second]
    assert kwargs["text_source"] == source


def test_without_columns_phrases_are_used_as_given(seen):
    verify.run_basis_reconstruction(PHRASES, KINDS, text_source="quote_and_phrase")
    assert seen[0][0] is PHRASES


def test_only_the_column_that_is_needed(seen):
    verify.run_basis_reconstruction(PHRASES, KINDS, quotes=QUOTES, text_source="quote")
    verify.run_basis_reconstruction(
        PHRASES, KINDS, unit_texts=UNITS, text_source="phrase"
    )
    assert seen[0][0][1] == "quote1 words"
    assert seen[1][0][1] == "phrase1 point"


@pytest.mark.parametrize(
    ("columns", "source", "message"),
    [
        ({"unit_texts": UNITS}, "quote_and_phrase", "needs quotes"),
        ({"unit_texts": UNITS}, "quote_and_unit", "needs quotes"),
        ({"quotes": QUOTES}, "quote_and_unit", "needs unit_texts"),
        ({"quotes": QUOTES[:-1]}, "quote", r"quotes \(11\)"),
        (
            {"quotes": QUOTES, "unit_texts": UNITS + ["x"]},
            "quote",
            r"unit_texts \(13\).*phrases \(12\)",
        ),
    ],
)
def test_missing_or_misaligned_columns_are_refused(seen, columns, source, message):
    with pytest.raises(ValueError, match=message):
        verify.run_basis_reconstruction(PHRASES, KINDS, text_source=source, **columns)
    assert not seen


def test_no_phrases_gives_the_usual_message():
    *_, markdown, n_kept = verify.run_basis_reconstruction(
        None, None, quotes=[], text_source="quote"
    )
    assert n_kept == 0
    assert "07_grounds" in markdown


def test_same_result_as_joining_the_text_first():
    joined = [
        verify.siding_row_text({"phrase": p, "quote": q}, "quote_and_phrase")
        for p, q in zip(PHRASES, QUOTES)
    ]
    before = verify.run_basis_reconstruction(joined, KINDS, **KWARGS)
    after = verify.run_basis_reconstruction(
        np.array(PHRASES, dtype=object),
        KINDS,
        quotes=np.array(QUOTES, dtype=object),
        **KWARGS,
    )
    assert after == before
    assert after[5] == N


def _column(values):
    return np.array(values, dtype=object)


@pytest.mark.parametrize("columns", [{}, {"quotes": QUOTES}])
def test_basis_columns_can_be_arrays(columns):
    expected = verify.run_basis_reconstruction(PHRASES, KINDS, **columns, **KWARGS)
    arrays = {name: _column(values) for name, values in columns.items()}
    result = verify.run_basis_reconstruction(
        _column(PHRASES), _column(KINDS), **arrays, **KWARGS
    )
    assert result == expected
    assert result[5] == N


def test_kind_columns_can_be_arrays():
    expected = verify.run_kind_reconstruction(PHRASES, KINDS, **KWARGS)
    result = verify.run_kind_reconstruction(_column(PHRASES), _column(KINDS), **KWARGS)
    assert result == expected
    assert result[5] == N


def test_lens_phrases_can_be_an_array():
    shares = np.eye(2)[[i % 2 for i in range(N)]]
    expected = verify.run_lens_reconstruction(
        PHRASES, responsibilities=shares, **KWARGS
    )
    result = verify.run_lens_reconstruction(
        _column(PHRASES), responsibilities=shares, **KWARGS
    )
    assert result == expected
    assert result[5] == N


def test_empty_array_columns_give_the_usual_message():
    *_, markdown, n_kept = verify.run_basis_reconstruction(_column([]), _column([]))
    assert n_kept == 0
    assert "07_grounds" in markdown
