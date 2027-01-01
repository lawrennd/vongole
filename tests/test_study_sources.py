"""Digests of the code behind a study's candidates."""

from __future__ import annotations

import hashlib
import importlib
import sys
from pathlib import Path
from types import ModuleType

import pytest

from vongole.candidates import (
    candidate_files,
    clear_candidates,
    get_candidates,
    load_candidate_paths,
    loaded_study_sources,
)
from vongole.evidence.digest import combined_digest
from vongole.evidence.study import read_study_source, study_sources

CANDIDATE = """\
from vongole import Spec
from vongole.candidates import candidate
{imports}

@candidate("{name}", Spec(inputs={{"x": "str"}}, outputs="str", effect="pure"))
def {name}(x=""):
    return x
"""


def _forget_study_modules() -> None:
    """Other tests load a ``_compute`` too, and a package with no file is easily missed."""
    for name in list(sys.modules):
        if name.split(".")[0] in ("_compute", "extra") or name.startswith(
            ("study_", "_vongole_candidate_")
        ):
            del sys.modules[name]


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A study root, with no study module loaded before or after."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    clear_candidates()
    _forget_study_modules()
    yield tmp_path.resolve()
    clear_candidates()
    _forget_study_modules()


def _write(root: Path, **files: str) -> None:
    """``a__b`` is ``a/b.py``."""
    for name, text in files.items():
        name = name.replace("__init__", ":").replace("__", "/").replace(":", "__init__")
        path = root / f"{name}.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def _covered(root: Path, start: str) -> set[str]:
    return set(study_sources(root / start, root))


@pytest.mark.parametrize(
    "statement",
    [
        "import analysis.tags",
        "from analysis import tags",
        "from analysis.tags import tag",
        "def f():\n    from analysis.tags import tag",
        "from ..analysis import tags",
        "from ..analysis.tags import *",
    ],
)
def test_a_helper_is_found_however_it_is_imported(root, statement):
    _write(root, compute__one=statement, analysis__tags="tag = 1")
    assert _covered(root, "compute/one.py") == {"compute/one.py", "analysis/tags.py"}


def test_imports_are_followed_through_helpers_and_cycles(root):
    _write(root, a="import b", b="import c", c="import a")
    assert _covered(root, "a.py") == {"a.py", "b.py", "c.py"}


def test_a_package_init_is_left_out_unless_a_name_comes_from_it(root):
    (root / "pkg").mkdir()
    (root / "pkg/__init__.py").write_text("from .other import thing\nname = 1")
    _write(
        root,
        pkg__one="",
        pkg__other="thing = 1",
        a="from pkg import one",
        b="from pkg import name",
    )
    assert _covered(root, "a.py") == {"a.py", "pkg/one.py"}
    assert _covered(root, "b.py") == {"b.py", "pkg/__init__.py", "pkg/other.py"}


def test_installed_packages_are_not_followed(root):
    _write(root, a="import json, vongole\nfrom vongole.functions import text")
    assert _covered(root, "a.py") == {"a.py"}


def test_digests_are_of_the_text_and_ignore_line_endings(root):
    _write(root, a="x = 1\n")
    digest = study_sources(root / "a.py", root)["a.py"]
    assert digest == hashlib.sha256(b"x = 1\n").hexdigest()
    (root / "a.py").write_bytes(b"x = 1\r\n")
    assert study_sources(root / "a.py", root)["a.py"] == digest
    _write(root, a="x = 2\n")
    assert study_sources(root / "a.py", root)["a.py"] != digest


def test_a_file_that_cannot_be_parsed_still_has_a_digest(root):
    _write(root, a="import b", b="def (")
    assert _covered(root, "a.py") == {"a.py", "b.py"}
    assert read_study_source(root / "b.py").imports == ()


def test_the_reader_can_be_replaced(root):
    _write(root, a="import b", b="")
    read = []
    study_sources(
        root / "a.py", root, read=lambda p: read.append(p.name) or read_study_source(p)
    )
    assert read == ["a.py", "b.py"]


def test_combined_digest_depends_on_names_and_digests_only():
    one = combined_digest({"a": "1", "b": "2"})
    assert one == combined_digest({"b": "2", "a": "1"})
    assert (
        len(
            {
                one,
                combined_digest({"a": "2", "b": "2"}),
                combined_digest({"c": "1", "b": "2"}),
            }
        )
        == 3
    )


def test_declared_candidates_are_read_without_importing(root):
    _write(
        root,
        a="""\
import vongole
raise RuntimeError("imported")

@vongole.candidate("one", spec)
def f(): ...

@candidate(name="two", spec=spec)
@other
@other("three")
async def g(): ...

@candidate(NAME, spec)
def h(): ...
""",
    )
    assert read_study_source(root / "a.py").candidates == ("one", "two")


def test_candidate_files_lists_what_is_loaded(root):
    _write(
        root,
        _compute____init__="",
        _compute__one=CANDIDATE.format(name="study_one", imports=""),
        _compute___private="raise RuntimeError",
        _compute__sub____init__="",
        _compute__sub__two=CANDIDATE.format(name="study_two", imports=""),
        extra=CANDIDATE.format(name="study_three", imports=""),
    )
    files = [
        p.relative_to(root).as_posix()
        for p in candidate_files(["_compute", "extra.py"], project_root=root)
    ]
    assert files == [
        "_compute/__init__.py",
        "_compute/one.py",
        "_compute/sub/__init__.py",
        "_compute/sub/two.py",
        "extra.py",
    ]
    load_candidate_paths(["_compute", "extra.py"], project_root=root)
    assert set(get_candidates()) == {"study_one", "study_two", "study_three"}
    assert set(files) == set(loaded_study_sources(root))


def test_loaded_sources_are_those_the_process_is_using(root):
    """Loading again reloads a candidate's file, but not the helpers it imports."""
    _write(
        root,
        _compute__cand=CANDIDATE.format(
            name="study_one", imports="from study_helpers import tags"
        ),
        study_helpers__tags="tag = 1",
    )
    load_candidate_paths(["_compute"], project_root=root)
    before = loaded_study_sources(root)
    assert before == study_sources(root / "_compute/cand.py", root)
    _write(
        root,
        _compute__cand=CANDIDATE.format(
            name="study_one", imports="from study_helpers import tags\n"
        ),
        study_helpers__tags="tag = 2",
    )
    assert loaded_study_sources(root) == before
    load_candidate_paths(["_compute"], project_root=root)
    after, on_disk = (
        loaded_study_sources(root),
        study_sources(root / "_compute/cand.py", root),
    )
    assert (
        after["_compute/cand.py"]
        == on_disk["_compute/cand.py"]
        != before["_compute/cand.py"]
    )
    assert (
        after["study_helpers/tags.py"]
        == before["study_helpers/tags.py"]
        != on_disk["study_helpers/tags.py"]
    )


def test_a_file_whose_folder_is_not_a_module_name(root):
    _write(root, **{"my-code__one": CANDIDATE.format(name="study_one", imports="")})
    load_candidate_paths(["my-code"], project_root=root)
    assert set(loaded_study_sources(root)) == {"my-code/one.py"}


def test_modules_that_are_not_the_studys_own_are_left_out(root, monkeypatch):
    """An environment kept in the study, and a module whose file has gone."""
    _write(root, env__lib__study_installed="", study_gone="")
    monkeypatch.setattr(sys, "path", [str(root / "env/lib"), str(root), *sys.path])
    importlib.invalidate_caches()
    importlib.import_module("study_installed")
    importlib.import_module("study_gone")
    (root / "study_gone.py").unlink()
    loose = ModuleType("_vongole_candidate_gone")
    loose.__file__ = str(root / "my-code/gone.py")
    monkeypatch.setitem(sys.modules, loose.__name__, loose)
    assert loaded_study_sources(root) == {}
