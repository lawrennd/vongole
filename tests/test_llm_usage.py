"""Usage and model version of each LLM request, for a caller that asks for them."""

from __future__ import annotations

import dataclasses
import inspect
import sys
import threading
import types
from types import SimpleNamespace

import pytest

from vongole import LLMUsage, collect_llm_usage, record_llm_usage
from vongole.functions import llm, phrases


class _FakeOpenAI:
    """Replies with fixed usage. ``usage`` and ``choices`` can be replaced by a test."""

    chat_usage = SimpleNamespace(prompt_tokens=11, completion_tokens=3)
    embed_usage = SimpleNamespace(prompt_tokens=5, total_tokens=5)
    choices = [SimpleNamespace(message=SimpleNamespace(content="a secret reply here"))]
    reported = {"model": "reported-model-2026"}
    embed_failures: list[Exception] = []

    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._chat))
        self.embeddings = SimpleNamespace(create=self._embed)

    def with_options(self, **_):
        return self

    def _chat(self, **kwargs):
        return SimpleNamespace(
            choices=self.choices, usage=self.chat_usage, **self.reported
        )

    def _embed(self, **kwargs):
        if self.embed_failures:
            raise self.embed_failures.pop()
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=[1.0, 2.0]) for _ in kwargs["input"]],
            usage=self.embed_usage,
            **self.reported,
        )


@pytest.fixture(autouse=True)
def fake_openai(monkeypatch):
    module = types.ModuleType("openai")
    monkeypatch.setattr(module, "OpenAI", _FakeOpenAI, raising=False)
    monkeypatch.setitem(sys.modules, "openai", module)
    monkeypatch.setattr(llm, "_client_cache", None)
    monkeypatch.setattr(_FakeOpenAI, "embed_failures", [])
    phrases.clear_embed_cache()
    yield
    phrases.clear_embed_cache()


CHAT = LLMUsage(
    kind="completion",
    model="asked-for",
    model_version="reported-model-2026",
    input_tokens=11,
    output_tokens=3,
)
EMBED = LLMUsage(
    kind="embedding",
    model="asked-for",
    model_version="reported-model-2026",
    input_tokens=5,
    output_tokens=None,
)


@pytest.mark.parametrize(
    "call",
    [
        lambda: llm.llm_complete("x", model="asked-for"),
        lambda: llm.llm_summarise("x", model="asked-for"),
        lambda: llm.llm_extract("x", "names", model="asked-for"),
        lambda: llm.llm_classify("x", ["a", "b"], model="asked-for"),
        lambda: llm.llm_chat([{"role": "user", "content": "x"}], model="asked-for"),
        lambda: llm.llm_classify_grounds("x", ["a", "b"], model="asked-for"),
    ],
)
def test_completions_record_usage_and_model(call):
    with collect_llm_usage() as usage:
        call()
    assert usage == [CHAT]


def test_embedding_records_usage_and_model():
    with collect_llm_usage() as usage:
        vectors = llm.llm_embed(["a", "b"], model="asked-for")
    assert vectors == [[1.0, 2.0], [1.0, 2.0]]
    assert usage == [EMBED]


def test_one_record_for_each_request():
    with collect_llm_usage() as usage:
        phrases.llm_extract_phrases(
            "some text",
            prompt_template="{text} {kind} {sentinel}",
            kinds=["concern", "benefit"],
            model="asked-for",
        )
    assert usage == [CHAT, CHAT]


def test_embedding_phrases_records_usage():
    with collect_llm_usage() as usage:
        phrases.llm_embed_extraction_phrases([{"phrase": "a"}], model="asked-for")
    assert usage == [EMBED]


@pytest.mark.parametrize("workers", [1, 4])
def test_prefetch_records_requests_made_on_its_own_threads(workers):
    column = [[{"phrase": f"p{i}"}] for i in range(6)]
    with collect_llm_usage() as usage:
        phrases.llm_embed_extraction_phrases(
            column[0],
            model="asked-for",
            prefetch_all=column,
            batch_size=2,
            workers=workers,
        )
    assert usage == [EMBED] * 3
    with collect_llm_usage() as later:
        phrases.llm_embed_extraction_phrases(
            column[1], model="asked-for", prefetch_all=column, batch_size=2
        )
    assert later == []  # Read from the cache, so nothing was used.


def test_usage_is_kept_when_the_reply_cannot_be_read(monkeypatch):
    monkeypatch.setattr(_FakeOpenAI, "choices", [])
    with collect_llm_usage() as usage:
        with pytest.raises(IndexError):
            llm.llm_complete("x", model="asked-for")
    assert usage == [CHAT]


def test_a_retried_embedding_is_recorded_once(monkeypatch):
    monkeypatch.setattr(_FakeOpenAI, "embed_failures", [RuntimeError("busy")])
    monkeypatch.setattr(llm, "_embed_error_is_retryable", lambda exc: True)
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    with collect_llm_usage() as usage:
        llm.llm_embed("a", model="asked-for")
    assert usage == [EMBED]


@pytest.mark.parametrize(
    "reported_usage",
    [
        None,
        SimpleNamespace(),
        SimpleNamespace(prompt_tokens=None, completion_tokens="3"),
    ],
)
def test_what_is_not_reported_is_none(monkeypatch, reported_usage):
    monkeypatch.setattr(_FakeOpenAI, "chat_usage", reported_usage)
    monkeypatch.setattr(_FakeOpenAI, "reported", {})
    with collect_llm_usage() as usage:
        assert llm.llm_complete("x", model="asked-for") == "a secret reply here"
    assert usage == [LLMUsage(kind="completion", model="asked-for")]
    assert usage[0].model_version is None
    assert usage[0].input_tokens is None
    assert usage[0].output_tokens is None


def test_a_reported_zero_is_zero(monkeypatch):
    zero = SimpleNamespace(prompt_tokens=4, completion_tokens=0)
    monkeypatch.setattr(_FakeOpenAI, "chat_usage", zero)
    with collect_llm_usage() as usage:
        llm.llm_complete("x")
    assert usage[0].output_tokens == 0


def test_threads_do_not_share_records():
    barrier = threading.Barrier(4)
    seen: dict[int, list[LLMUsage]] = {}

    def worker(n: int) -> None:
        with collect_llm_usage() as usage:
            barrier.wait()
            for _ in range(n):
                llm.llm_complete("x", model=f"model-{n}")
            barrier.wait()
        seen[n] = usage

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(1, 5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for n in range(1, 5):
        assert [u.model for u in seen[n]] == [f"model-{n}"] * n


def test_an_outer_block_also_gets_the_records_of_an_inner_one():
    with collect_llm_usage() as outer:
        llm.llm_complete("x", model="first")
        with collect_llm_usage() as inner:
            llm.llm_complete("x", model="second")
    assert [u.model for u in inner] == ["second"]
    assert [u.model for u in outer] == ["first", "second"]


def test_nothing_is_added_after_the_block_ends():
    with collect_llm_usage() as usage:
        pass
    llm.llm_complete("x")
    assert usage == []


def test_collection_ends_when_the_block_raises():
    with pytest.raises(KeyError):
        with collect_llm_usage() as usage:
            raise KeyError("x")
    llm.llm_complete("x")
    assert usage == []


def test_an_injected_callable_can_report_its_own_usage():
    own = LLMUsage(kind="completion", model="local", input_tokens=2, output_tokens=1)

    def complete(prompt, **_):
        record_llm_usage(own)
        return "injected"

    with collect_llm_usage() as usage:
        assert llm.llm_complete("x", complete=complete) == "injected"
        llm.llm_complete("x", complete=lambda prompt, **_: "silent")
    assert usage == [own]
    record_llm_usage(own)  # Does nothing when no one is collecting.


def test_records_hold_no_prompt_or_reply():
    with collect_llm_usage() as usage:
        llm.llm_complete("a secret prompt", system_prompt="a secret system prompt")
    assert "secret" not in repr(usage)
    assert {f.name for f in dataclasses.fields(LLMUsage)} == {
        "kind",
        "model",
        "model_version",
        "input_tokens",
        "output_tokens",
    }


def test_signatures_do_not_mention_usage():
    for fn in (llm.llm_complete, llm.llm_embed, phrases.llm_extract_phrases):
        assert not [p for p in inspect.signature(fn).parameters if "usage" in p]
