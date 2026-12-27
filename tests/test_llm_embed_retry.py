"""Default llm_embed retries transient OpenAI errors instead of failing the row."""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace

import pytest

from vongole.functions import llm


class APIConnectionError(Exception):
    pass


class APITimeoutError(APIConnectionError):
    pass


class APIStatusError(Exception):
    def __init__(self, message="", status_code=429, code=None, type=None, headers=None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.type = type
        self.response = SimpleNamespace(headers=headers or {})


@pytest.fixture
def sleeps(monkeypatch):
    waits: list[float] = []
    monkeypatch.setattr(llm.time, "sleep", waits.append)
    return waits


@pytest.fixture
def openai_stub(monkeypatch):
    """Fake client that raises each queued error, then returns embeddings."""
    state = SimpleNamespace(errors=[], calls=0, options=[])

    def create(model, input, **_):
        state.calls += 1
        if state.errors:
            raise state.errors.pop(0)
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=[0.0, 2.0]) for _ in input]
        )

    class OpenAI:
        def __init__(self):
            self.embeddings = SimpleNamespace(create=create)

        def with_options(self, **options):
            state.options.append(options)
            return self

    module = types.ModuleType("openai")
    for name, value in {
        "OpenAI": OpenAI,
        "APIConnectionError": APIConnectionError,
        "APITimeoutError": APITimeoutError,
        "APIStatusError": APIStatusError,
    }.items():
        setattr(module, name, value)
    monkeypatch.setitem(sys.modules, "openai", module)
    monkeypatch.setattr(llm, "_client_cache", None)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    return state


def test_embed_retries_rate_limit_then_succeeds(openai_stub, sleeps):
    message = "Rate limit reached (TPM). Please try again in 20ms."
    openai_stub.errors = [APIStatusError(message), APIStatusError(message)]
    assert llm.llm_embed("hello") == [[0.0, 2.0]]
    assert openai_stub.calls == 3
    assert sleeps == [1.0, 2.0]


def test_embed_rate_limit_gives_up_after_attempts(openai_stub, sleeps):
    openai_stub.errors = [APIStatusError() for _ in range(20)]
    with pytest.raises(APIStatusError):
        llm.llm_embed("hello")
    assert openai_stub.calls == llm._EMBED_RETRY_ATTEMPTS
    assert len(sleeps) == llm._EMBED_RETRY_ATTEMPTS - 1


@pytest.mark.parametrize(
    "error",
    [
        APIConnectionError(),
        APITimeoutError(),
        APIStatusError(status_code=408),
        APIStatusError(status_code=409),
        APIStatusError(status_code=500),
        APIStatusError(status_code=503),
    ],
    ids=["connection", "timeout", "408", "409", "500", "503"],
)
def test_embed_retries_transient_errors(openai_stub, sleeps, error):
    openai_stub.errors = [error]
    assert llm.llm_embed("hello") == [[0.0, 2.0]]
    assert openai_stub.calls == 2
    assert sleeps == [1.0]


@pytest.mark.parametrize(
    "error",
    [
        APIStatusError(code="insufficient_quota"),
        APIStatusError(type="insufficient_quota"),
        APIStatusError(status_code=400),
        APIStatusError(status_code=401),
        ValueError("not from OpenAI"),
    ],
    ids=["quota-code", "quota-type", "400", "401", "other"],
)
def test_embed_fails_at_once_on_permanent_errors(openai_stub, sleeps, error):
    openai_stub.errors = [error]
    with pytest.raises(type(error)):
        llm.llm_embed("hello")
    assert openai_stub.calls == 1
    assert sleeps == []


@pytest.mark.parametrize(
    ("retry_after", "expected"),
    [("7", 7.0), ("0.01", 1.0), ("3600", 60.0), ("not a number", 1.0)],
    ids=["honoured", "below-backoff", "capped", "malformed"],
)
def test_embed_retry_after_header(openai_stub, sleeps, retry_after, expected):
    openai_stub.errors = [APIStatusError(headers={"retry-after": retry_after})]
    llm.llm_embed("hello")
    assert sleeps == [expected]


def test_embed_waits_for_hint_in_message(openai_stub, sleeps):
    openai_stub.errors = [APIStatusError("Please try again in 5.5s.")]
    llm.llm_embed("hello")
    assert sleeps == [5.5]


def test_embed_turns_off_client_retries(openai_stub):
    llm.llm_embed("hello")
    assert openai_stub.options == [{"max_retries": 0}]


def test_injected_embed_is_not_retried(sleeps):
    calls = []

    def embed(payload, model=None, **_):
        calls.append(payload)
        raise RuntimeError("injected")

    with pytest.raises(RuntimeError, match="injected"):
        llm.llm_embed("hello", embed=embed)
    assert len(calls) == 1
    assert sleeps == []
