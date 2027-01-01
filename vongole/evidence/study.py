"""Digests of the source code behind a study's candidates.

A candidate (``vongole.candidates``) lives in the study and often imports helpers
from elsewhere in it. These functions find the files it depends on, so that a
study can record the code its results came from and notice when it changes.

Source is parsed, never imported. Imports are followed to any module under the
study's root, including imports inside functions. ``vongole.evidence.digest``
lists what following imports does not cover; the same applies here. Data files
that the code opens are not covered either.
"""

from __future__ import annotations

import ast
import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from vongole.evidence.digest import Imports, _import_statements, _imported_modules


@dataclass(frozen=True)
class StudySource:
    """What one source file holds, as far as digests are concerned."""

    sha256: str
    imports: Imports = ()
    candidates: tuple[str, ...] = ()


def read_study_source(path: Path) -> StudySource:
    """Read one file. A file that cannot be parsed has a digest and nothing else.

    The digest is of the file with line endings normalised to ``\\n``.
    """
    data = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    sha256 = hashlib.sha256(data).hexdigest()
    try:
        tree = ast.parse(data)
    except (SyntaxError, ValueError):
        return StudySource(sha256)
    return StudySource(sha256, _import_statements(tree), _declared_names(tree))


def _declared_names(tree: ast.AST) -> tuple[str, ...]:
    """Names given as text to ``@candidate(...)``."""
    names = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for call in node.decorator_list:
            if not isinstance(call, ast.Call):
                continue
            called = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
            if called != "candidate":
                continue
            given = [
                *call.args[:1],
                *(k.value for k in call.keywords if k.arg == "name"),
            ]
            names += [
                arg.value
                for arg in given
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
            ]
    return tuple(names)


def study_module_path(module: str, root: Path) -> Path | None:
    """Source file of ``module`` under ``root``, or None if it is not there."""
    parts = module.split(".")
    if not all(part.isidentifier() for part in parts):
        return None
    base = root.joinpath(*parts)
    for path in (base / "__init__.py", base.with_suffix(".py")):
        if path.is_file():
            return path
    return None


def study_sources(
    path: Path,
    root: Path,
    *,
    read: Callable[[Path], StudySource] = read_study_source,
) -> dict[str, str]:
    """SHA-256 of ``path`` and each file under ``root`` that it imports.

    Files are named by their path from ``root``. ``read`` can be given to keep
    what was read between calls.
    """
    covered: dict[str, str] = {}
    pending = [path]
    while pending:
        path = pending.pop()
        relative = path.relative_to(root)
        if relative.as_posix() in covered:
            continue
        source = read(path)
        covered[relative.as_posix()] = source.sha256
        parts = relative.parent.parts
        if path.name != "__init__.py":
            parts = (*parts, path.stem)
        names = _imported_modules(
            ".".join(parts), path, source.imports, lambda m: study_module_path(m, root)
        )
        pending.extend(
            found
            for name in names
            if (found := study_module_path(name, root)) is not None
        )
    return covered
