"""One shared, thread-safe OpenAI client for the default llm helpers (lynguine CIP-0034)."""

from __future__ import annotations

import sys
import threading
import time
import types
from types import SimpleNamespace

import pytest

from vongole.functions import llm


class _FakeOpenAI:
    instances: list[_FakeOpenAI] = []

    def __init__(self):
        time.sleep(0.01)  # widen the window for a construction race
        self.api_key = llm.os.environ.get("OPENAI_API_KEY")
        _FakeOpenAI.instances.append(self)
        message = SimpleNamespace(content="ok")
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kw: SimpleNamespace(
                    choices=[SimpleNamespace(message=message)]
                )
            )
        )
        self.embeddings = SimpleNamespace(
            create=lambda **kw: SimpleNamespace(
                data=[SimpleNamespace(embedding=[0.0]) for _ in kw["input"]]
            )
        )

    def with_options(self, **_):
        return self


@pytest.fixture(autouse=True)
def fake_openai(monkeypatch):
    module = types.ModuleType("openai")
    module.OpenAI = _FakeOpenAI
    monkeypatch.setitem(sys.modules, "openai", module)
    monkeypatch.setattr(llm, "_client_cache", None)
    monkeypatch.setenv("OPENAI_API_KEY", "key-a")
    _FakeOpenAI.instances = []
    yield


def test_eight_threads_share_one_construction():
    barrier = threading.Barrier(8)
    clients = []

    def worker():
        barrier.wait()
        clients.append(llm._openai_client("test", "complete="))

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(_FakeOpenAI.instances) == 1
    assert all(c is clients[0] for c in clients)


def test_changed_api_key_builds_new_client(monkeypatch):
    first = llm._openai_client("test", "complete=")
    assert llm._openai_client("test", "complete=") is first
    monkeypatch.setenv("OPENAI_API_KEY", "key-b")
    second = llm._openai_client("test", "complete=")
    assert second is not first
    assert second.api_key == "key-b"


def test_changed_base_url_builds_new_client(monkeypatch):
    first = llm._openai_client("test", "complete=")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:9999/v1")
    assert llm._openai_client("test", "complete=") is not first


def test_default_complete_and_embed_reuse_the_client():
    assert llm.llm_complete("hello") == "ok"
    assert llm.llm_summarise("hello") == "ok"
    assert llm.llm_embed(["a", "b"]) == [[0.0], [0.0]]
    assert len(_FakeOpenAI.instances) == 1


def test_injected_callables_do_not_build_a_client():
    assert (
        llm.llm_complete("hi", complete=lambda prompt, **kw: "injected") == "injected"
    )
    assert llm.llm_embed("hi", embed=lambda payload, **kw: [[1.0]]) == [[1.0]]
    assert _FakeOpenAI.instances == []
