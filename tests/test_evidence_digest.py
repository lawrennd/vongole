"""Stored evidence is tied to the code it was recorded for."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

import vongole.seeds as seeds_mod
from vongole.evidence import digest as digest_mod
from vongole.evidence import load_evidence_artefact
from vongole.functions import numeric
from vongole.registry import AdmissionError, clear_registry, get_registry
from vongole.seeds import load_seeds


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    def reset():
        clear_registry()
        seeds_mod._SEEDS_LOADED = False
        digest_mod._module_digest.cache_clear()

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    reset()
    yield
    reset()


@pytest.fixture
def edit_source(monkeypatch):
    """Make one module appear edited, without touching its file."""

    def edit(relative_path: str, extra: str = "\n# edited\n") -> None:
        target = digest_mod._PACKAGE_ROOT / relative_path
        assert target.is_file()
        original = digest_mod._read_source
        monkeypatch.setattr(
            digest_mod,
            "_read_source",
            lambda path: original(path) + (extra if path == target else ""),
        )
        digest_mod._module_digest.cache_clear()

    return edit


def _digest(module: str) -> str:
    return digest_mod._module_digest(module)[0]


def test_every_stored_record_has_the_current_digest():
    components = load_evidence_artefact()["components"]
    load_seeds()
    assert set(components) == set(get_registry())
    for name, entry in get_registry().items():
        live = digest_mod.implementation_digest(entry.primary().callable)
        assert components[name]["implementation_sha256"] == live, name


def test_changed_module_is_refused(edit_source):
    edit_source("functions/numeric.py")
    with pytest.raises(AdmissionError, match="'add'.*VONGOLE_REVERIFY_L1=1"):
        load_seeds()


def test_function_replaced_at_run_time_is_refused(monkeypatch):
    def add(a, b):
        return 999

    add.__module__ = numeric.add.__module__
    add.__qualname__ = numeric.add.__qualname__
    monkeypatch.setattr(numeric, "add", add)
    with pytest.raises(AdmissionError, match="'add'.*not part of the source"):
        load_seeds()


@pytest.mark.parametrize("stale", [None, "0" * 64])
def test_missing_or_wrong_digest_is_refused(monkeypatch, stale):
    artefact = json.loads(json.dumps(load_evidence_artefact()))
    if stale is None:
        del artefact["components"]["add"]["implementation_sha256"]
    else:
        artefact["components"]["add"]["implementation_sha256"] = stale
    monkeypatch.setattr(
        "vongole.evidence.load_evidence_artefact", lambda *a, **k: artefact
    )
    with pytest.raises(AdmissionError, match="'add' does not match the current code"):
        load_seeds()


@pytest.mark.parametrize(
    ("module", "helper"),
    [
        # Direct import.
        ("vongole.functions.sequence", "functions/distance.py"),
        # Through share_compare, which verify imports inside a function.
        ("vongole.functions.verify", "functions/compare.py"),
        # ``from . import subjects`` in a package.
        ("vongole.functions.grain.mppca", "functions/grain/mppca/subjects.py"),
        # Through several modules.
        ("vongole.functions.grain.fit", "functions/grain/mppca/ppca.py"),
    ],
)
def test_helper_change_changes_digest(edit_source, module, helper):
    before = _digest(module)
    edit_source(helper)
    assert _digest(module) != before


@pytest.mark.parametrize(
    "unrelated",
    ["registry.py", "candidates.py", "seeds.py", "functions/text.py"],
)
def test_unrelated_change_keeps_digest(edit_source, unrelated):
    before = _digest("vongole.functions.grain.fit")
    edit_source(unrelated)
    assert _digest("vongole.functions.grain.fit") == before


def test_line_endings_do_not_matter(tmp_path):
    unix, windows = tmp_path / "unix.py", tmp_path / "windows.py"
    unix.write_bytes(b"a = 1\nb = 2\n")
    windows.write_bytes(b"a = 1\r\nb = 2\r\n")
    assert digest_mod._read_source(unix) == digest_mod._read_source(windows)


def test_computing_digests_imports_nothing():
    code = (
        "import sys; from vongole.evidence.digest import _module_digest; "
        "before = set(sys.modules); "
        "[_module_digest('vongole.functions.' + m) for m in "
        "('grain.mppca', 'llm', 'nlp', 'viz', 'distance')]; "
        "print(sorted(set(sys.modules) - before))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "[]"
