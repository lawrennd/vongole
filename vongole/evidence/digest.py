"""Digest of the source code behind an admitted component.

Stored evidence describes one version of a function. The digest ties it to that
version, so evidence stops attaching when the code changes.

It covers the module that defines the function and every ``vongole.functions``
module that module imports, directly or indirectly, including imports inside
functions. Source is parsed, never imported, so optional packages are not needed.

For a function that lynguine registers (:mod:`vongole.access`) it also covers the
``lynguine`` modules it imports in the same way, and the data files named with it.

Not covered:

- Registry code (``vongole.registry``, ``vongole.candidates`` and so on). Grain
  modules reach almost the whole package through it, so following it would
  invalidate their evidence on nearly every edit.
- Third-party packages.
- Imports built at run time, for example with ``importlib``.
- The ``__init__`` of a parent package, unless a name is imported from it.

``vongole.evidence.study`` follows imports in the same way through a study's own
code, for candidates.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import inspect
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

from vongole.registry import AdmissionError

FUNCTIONS_PACKAGE = "vongole.functions"

# The one other package whose functions vongole can describe. It is never imported here.
ACCESS_PACKAGE = "lynguine"

_PACKAGE_ROOT = Path(__file__).resolve().parents[1]


def in_package(module: str, package: str) -> bool:
    return module == package or module.startswith(package + ".")


def _package_root(package: str) -> Path | None:
    """Folder of ``vongole`` or the access package, or None."""
    if package == "vongole":
        return _PACKAGE_ROOT
    if package != ACCESS_PACKAGE:
        return None
    spec = importlib.util.find_spec(package)
    if spec is None or spec.origin is None:
        return None
    return Path(spec.origin).resolve().parent


def _module_path(module: str) -> Path | None:
    """Source file of a module that a digest can cover, or None."""
    parts = module.split(".")
    root = _package_root(parts[0])
    if root is None:
        return None
    base = root.joinpath(*parts[1:])
    for path in (base / "__init__.py", base.with_suffix(".py")):
        if path.is_file():
            return path
    return None


def _read_source(path: Path) -> str:
    """Source text with line endings normalised to ``\\n``."""
    text = path.read_bytes().decode("utf-8")
    return text.replace("\r\n", "\n").replace("\r", "\n")


# Import statements as written: (level, module, name). ``import a.b`` has no name.
Imports = tuple[tuple[int, str, str | None], ...]
Locate = Callable[[str], Path | None]


def _import_statements(tree: ast.AST) -> Imports:
    found: dict[tuple[int, str, str | None], None] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found[0, alias.name, None] = None
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                found[node.level, node.module or "", alias.name] = None
    return tuple(found)


def _imported_modules(
    module: str, path: Path, imports: Imports, locate: Locate
) -> set[str]:
    """Names of the modules ``imports`` leads to, of those ``locate`` can find."""
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    found: set[str] = set()
    for level, base, name in imports:
        if level:
            parents = package.split(".")
            parents = parents[: len(parents) - level + 1]
            base = ".".join([*parents, base] if base else parents)
        # ``from pkg import name``: a submodule, or an attribute of pkg.
        submodule = f"{base}.{name}"
        found.add(submodule if name is not None and locate(submodule) else base)
    return {name for name in found if locate(name) is not None}


def _functions_path(module: str) -> Path | None:
    """Source file of a ``vongole.functions`` module, or None for any other."""
    return _module_path(module) if in_package(module, FUNCTIONS_PACKAGE) else None


def _access_path(module: str) -> Path | None:
    """As :func:`_functions_path`, and also the source file of a ``lynguine`` module."""
    if in_package(module, ACCESS_PACKAGE):
        return _module_path(module)
    return _functions_path(module)


def _covered_sources(module: str) -> dict[str, tuple[Path, str]]:
    """Path and source of ``module`` and the modules it depends on, by name."""
    covered: dict[str, tuple[Path, str]] = {}
    pending = [module]
    while pending:
        name = pending.pop()
        if name in covered:
            continue
        path = _module_path(name)
        if path is None:
            raise AdmissionError(f"Cannot find the source of module {name!r}")
        source = _read_source(path)
        covered[name] = (path, source)
        imports = _import_statements(ast.parse(source))
        # vongole's components do not follow imports of lynguine, which some of them use.
        locate = _access_path if in_package(name, ACCESS_PACKAGE) else _functions_path
        pending.extend(_imported_modules(name, path, imports, locate))
    return covered


def combined_digest(digests: Mapping[str, str]) -> str:
    """One SHA-256 for several named ones, whatever their order."""
    digest = hashlib.sha256()
    for name in sorted(digests):
        digest.update(f"{name}\0{digests[name]}\n".encode("utf-8"))
    return digest.hexdigest()


@lru_cache(maxsize=None)
def _module_digest(module: str) -> tuple[str, frozenset[Path]]:
    """Digest of ``module`` with its dependencies, and the files it covers.

    Cached because source files do not change under a running process in normal
    use, and several components share each module.
    """
    covered = _covered_sources(module)
    digest = combined_digest(
        {
            name: hashlib.sha256(source.encode("utf-8")).hexdigest()
            for name, (_, source) in covered.items()
        }
    )
    return digest, frozenset(path for path, _ in covered.values())


def module_digest(module: str) -> str:
    """SHA-256 of ``module`` and the covered modules it imports."""
    return _module_digest(module)[0]


def _data_file_digest(package: str, name: str) -> str:
    root = _package_root(package)
    if root is None:
        raise AdmissionError(f"Cannot find the package {package!r}")
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise AdmissionError(f"Data file {name!r} is not a file in {package!r}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def implementation_digest(
    implementation: Callable[..., Any], data_files: Iterable[str] = ()
) -> str:
    """SHA-256 of the source that ``implementation`` depends on.

    ``data_files`` are files whose contents change what it does. Their paths are
    relative to its package, with forward slashes.

    Raises :class:`AdmissionError` if its code comes from a file the digest does
    not cover, for example when a function was replaced at run time.
    """
    module = getattr(implementation, "__module__", "") or ""
    digest, files = _module_digest(module)
    try:
        source_file = inspect.getsourcefile(inspect.unwrap(implementation))
    except TypeError:
        source_file = None
    if source_file is None or Path(source_file).resolve() not in files:
        raise AdmissionError(
            f"{module}.{getattr(implementation, '__qualname__', '?')} is defined in "
            f"{source_file or 'an unknown file'}, which is not part of the source of "
            f"module {module!r}"
        )
    names = sorted(set(data_files))
    if not names:
        return digest
    combined = hashlib.sha256(f"{digest}\n".encode("utf-8"))
    package = module.partition(".")[0]
    for name in names:
        combined.update(f"{name}\0{_data_file_digest(package, name)}\n".encode("utf-8"))
    return combined.hexdigest()
