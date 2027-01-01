"""Staged candidate compute registry (CIP-000A / REQ-0005).

Candidates are study-local free functions declared with :class:`vongole.Spec`
that have passed L0 signature validation and shadow checks, but live outside
``vongole.*`` and have not yet been admitted with L1 evidence.

Invariants:
- Candidates live in ``_CANDIDATES``, never in ``vongole.registry._REGISTRY``,
  and ``admitted_compute_entries()`` never returns them.
- Candidates resolve only under ``compute_profile="development"`` when loaded
  from operator-supplied ``candidate_paths`` confined to ``project_root``.
- Under ``restricted`` or ``unrestricted``, candidate names fail closed with a
  candidate-specific error naming the candidate's origin.
"""

from __future__ import annotations

import contextlib
import contextvars
import functools
import importlib
import importlib.util
import inspect
import os
import sys
from collections.abc import (
    Callable,
    Generator,
    Iterable,
    Mapping,
    MutableMapping,
    Sequence,
)
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from vongole.evidence.study import read_study_source, study_module_path
from vongole.registry import (
    AdmissionError,
    Spec,
    _is_bound_method,
    _module_allowed,
    _omit_missing_defaults,
    check_spec_signature,
    get_registry,
    lynguine_access_names,
)
from vongole.seeds import load_seeds

PROFILE_DEVELOPMENT = "development"

_LOOSE_MODULE_PREFIX = "_vongole_candidate_"


@dataclass(frozen=True)
class CandidateEntry:
    """One study-local candidate compute declaration."""

    name: str
    spec: Spec
    callable: Callable[..., Any]
    origin: str
    note: str = ""

    def promotion_requirements(self) -> list[str]:
        """List concrete gates still required to admit this candidate."""
        reqs: list[str] = []
        if not _module_allowed(self.callable):
            reqs.append("move implementation to a vongole.* module")
        if not self.spec.properties:
            reqs.append("declare non-empty Spec.properties")
        reqs.append("supply L1 examples and record stored L1 evidence")
        return reqs


_CANDIDATES: MutableMapping[str, CandidateEntry] = {}

_ACTIVE_DEV_RECORDER: contextvars.ContextVar[Callable[[str], None] | None] = (
    contextvars.ContextVar("_vongole_active_dev_recorder", default=None)
)


def clear_candidates() -> None:
    """Clear all registered candidates (test helper)."""
    _CANDIDATES.clear()


def get_candidates() -> Mapping[str, CandidateEntry]:
    """Return a read-only snapshot of registered candidates."""
    return dict(_CANDIDATES)


def list_candidates() -> list[CandidateEntry]:
    """Return registered candidates sorted by name."""
    return [entry for _, entry in sorted(_CANDIDATES.items())]


def _callable_origin(fn: Callable[..., Any]) -> str:
    try:
        src = inspect.getsourcefile(fn)
    except (TypeError, OSError):
        src = None
    if src:
        resolved = Path(src).resolve()
        try:
            return str(resolved.relative_to(Path.cwd().resolve()))
        except ValueError:
            return str(resolved)
    return getattr(fn, "__module__", "") or "<unknown>"


def _check_not_shadowing(name: str, *, origin: str | None = None) -> None:
    loc = f" (origin {origin!r})" if origin else ""
    if name in get_registry():
        raise AdmissionError(
            f"Refusing candidate {name!r}{loc}: "
            "shadows an admitted vongole component"
        )
    if name in lynguine_access_names():
        raise AdmissionError(
            f"Refusing candidate {name!r}{loc}: "
            "shadows a lynguine access name"
        )


def candidate(
    name: str,
    spec: Spec,
    *,
    note: str = "",
    load_seed_components: bool = True,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Declare a study-local candidate compute function (L0 gate).

    Validates ``spec``, rejects bound methods and shadows of admitted vongole
    or lynguine access names, runs ``check_spec_signature``, and registers the
    callable in the candidate table (never in the admitted registry).
    """
    if not name or not isinstance(name, str):
        raise AdmissionError("Candidate name must be a non-empty string")

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        spec.validate()
        if _is_bound_method(fn):
            raise AdmissionError(
                f"Refusing candidate {name!r}: bound methods are not admissible"
            )
        if not callable(fn):
            raise AdmissionError(
                f"Refusing candidate {name!r}: implementation is not callable"
            )
        if load_seed_components:
            load_seeds()
        origin = _callable_origin(fn)
        _check_not_shadowing(name, origin=origin)
        check_spec_signature(name, spec, fn)

        existing = _CANDIDATES.get(name)
        if existing is not None and existing.callable is not fn:
            existing_src = (
                inspect.getsourcefile(existing.callable) or existing.origin
            )
            new_src = inspect.getsourcefile(fn) or origin
            if Path(existing_src).resolve() != Path(new_src).resolve():
                raise AdmissionError(
                    f"Candidate {name!r} is already defined at {existing.origin!r}"
                )

        entry = CandidateEntry(
            name=name,
            spec=spec,
            callable=fn,
            origin=origin,
            note=note,
        )
        # ty: the attribute marks the function as a candidate; Callable has no such field.
        fn.__candidate__ = {  # ty: ignore[missing-attribute]
            "name": name,
            "spec": spec,
            "note": note,
            "origin": origin,
        }
        _CANDIDATES[name] = entry
        return fn

    return decorator


@contextlib.contextmanager
def development_resolution_scope(
    on_invoke: Callable[[str], None] | None = None,
) -> Generator[None, None, None]:
    """Enable internal candidate stub lookups for the duration of a call."""
    recorder = on_invoke if on_invoke is not None else (lambda _name: None)
    token = _ACTIVE_DEV_RECORDER.set(recorder)
    try:
        yield
    finally:
        _ACTIVE_DEV_RECORDER.reset(token)


def wrap_for_development_scope(
    fn: Callable[..., Any],
    *,
    on_invoke: Callable[[str], None] | None = None,
    candidate_name: str | None = None,
) -> Callable[..., Any]:
    """Wrap ``fn`` so execution records ``candidate_name`` and enables stub lookups."""

    @functools.wraps(fn)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if candidate_name is not None and on_invoke is not None:
            on_invoke(candidate_name)
        with development_resolution_scope(on_invoke):
            return fn(*args, **kwargs)

    return wrapped


def resolve_internal_candidate(name: str) -> Callable[..., Any] | None:
    """Resolve a candidate from an internal vongole stub when under development.

    Returns ``None`` under ``restricted``, ``unrestricted``, or whenever no
    development resolution scope is active.
    """
    recorder = _ACTIVE_DEV_RECORDER.get()
    if recorder is None:
        return None
    entry = _CANDIDATES.get(name)
    if entry is None:
        return None
    _check_not_shadowing(name, origin=entry.origin)
    guarded = _omit_missing_defaults(entry.spec, entry.callable)

    @functools.wraps(guarded)
    def invoked(*args: Any, **kwargs: Any) -> Any:
        recorder(name)
        return guarded(*args, **kwargs)

    return invoked


def candidate_compute_entries(
    *,
    on_invoke: Callable[[str], None] | None = None,
) -> list[dict[str, Any]]:
    """Emit lynguine compute registry dicts for registered candidates.

    Re-checks every candidate against the admitted registry and access
    namespace so that once a candidate is promoted into vongole, any lingering
    local copy fails immediately as a shadow.
    """
    entries: list[dict[str, Any]] = []
    for name, entry in sorted(_CANDIDATES.items()):
        _check_not_shadowing(name, origin=entry.origin)
        guarded = _omit_missing_defaults(entry.spec, entry.callable)
        fn = wrap_for_development_scope(
            guarded,
            on_invoke=on_invoke,
            candidate_name=name,
        )
        entries.append(
            {
                "name": name,
                "function": fn,
                "context": False,
                "default_args": {},
                "effect": entry.spec.effect,
                "version": entry.spec.version,
                "docstr": (
                    f"vongole-candidate ({entry.spec.effect}); "
                    f"origin={entry.origin}"
                ),
            }
        )
    return entries


def candidate_not_admitted_error(
    name: str,
    profile: str,
) -> ValueError | None:
    """Return a candidate-specific lookup error when ``name`` is a candidate."""
    entry = _CANDIDATES.get(name)
    if entry is None:
        return None
    return ValueError(
        f"{name!r} is a candidate (origin {entry.origin!r}), not admitted; "
        f"available only under compute_profile={PROFILE_DEVELOPMENT!r} "
        f"(current compute_profile={profile!r})"
    )


def _ensure_confined(path: Path, root: Path, *, raw: str) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            f"Candidate path {raw!r} resolves to {str(resolved)!r}, "
            f"outside project root {str(root)!r}"
        ) from exc
    return resolved


def _import_file_under_root(py_file: Path, root: Path) -> None:
    rel = py_file.relative_to(root)
    parts = list(rel.parts)
    if parts[-1] == "__init__.py":
        mod_parts = parts[:-1]
    else:
        mod_parts = parts[:-1] + [py_file.stem]

    if mod_parts and all(part.isidentifier() for part in mod_parts):
        mod_name = ".".join(mod_parts)
        _LOADED_SOURCES.pop(mod_name, None)
        if mod_name in sys.modules:
            importlib.reload(sys.modules[mod_name])
        else:
            importlib.import_module(mod_name)
        return

    slug = "_".join(
        "".join(ch if ch.isalnum() else "_" for ch in part) for part in parts
    )
    mod_name = f"{_LOOSE_MODULE_PREFIX}{slug}"
    spec = importlib.util.spec_from_file_location(mod_name, py_file)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load candidate module from {str(py_file)!r}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)


def candidate_files(
    candidate_paths: Iterable[str | os.PathLike[str]],
    *,
    project_root: str | os.PathLike[str],
) -> list[Path]:
    """The files :func:`load_candidate_paths` imports, in order, without importing them.

    Raises the same :class:`ValueError` for a path that is missing or outside
    ``project_root``.
    """
    root = Path(project_root).resolve()
    targets: list[Path] = []
    for raw_item in candidate_paths:
        raw_str = os.fspath(raw_item)
        candidate_path = Path(raw_str)
        if not candidate_path.is_absolute():
            candidate_path = root / candidate_path
        target = _ensure_confined(candidate_path, root, raw=raw_str)
        if not target.exists():
            raise ValueError(
                f"Candidate path {raw_str!r} does not exist under {str(root)!r}"
            )
        targets.append(target)

    files: list[Path] = []
    for target in targets:
        if target.is_file():
            if target.suffix != ".py":
                raise ValueError(
                    f"Candidate file {str(target)!r} must be a .py module"
                )
            files.append(target)
            continue

        if not target.is_dir():
            raise ValueError(
                f"Candidate path {str(target)!r} is neither a directory nor a .py file"
            )

        pkg_init = target / "__init__.py"
        found = [pkg_init] if pkg_init.exists() else []
        for py_file in sorted(target.rglob("*.py")):
            if "__pycache__" in py_file.parts or py_file == pkg_init:
                continue
            if py_file.stem.startswith("_") and py_file.name != "__init__.py":
                continue
            found.append(py_file)
        files += [_ensure_confined(path, root, raw=str(path)) for path in found]
    return files


# Study modules by name: the module, and the digest of its file when it was loaded.
_LOADED_SOURCES: dict[str, tuple[ModuleType, Path, str]] = {}


def loaded_study_sources(project_root: str | os.PathLike[str]) -> dict[str, str]:
    """SHA-256 of the study files this process has loaded, as they were then.

    A process keeps the helpers it has imported even if their files change, so
    this can differ from what is on disk. Files are named by their path from
    ``project_root``.

    A module is first noted when candidates are loaded, or on the first call
    after it was imported. A change between its import and that call is missed.
    """
    root = Path(project_root).resolve()
    for name, module in list(sys.modules.items()):
        noted = _LOADED_SOURCES.get(name)
        if noted is not None and noted[0] is module:
            continue
        file = getattr(module, "__file__", None)
        if not isinstance(file, str):
            continue
        if name.startswith(_LOOSE_MODULE_PREFIX):
            path = Path(file)
        else:
            # A module of an environment kept inside the study is not the study's.
            found = study_module_path(name, root)
            if found is None or found.resolve() != Path(file).resolve():
                continue
            path = found
        try:
            sha256 = read_study_source(path).sha256
        except OSError:
            continue
        _LOADED_SOURCES[name] = (module, path, sha256)
    return {
        path.relative_to(root).as_posix(): sha256
        for name, (module, path, sha256) in _LOADED_SOURCES.items()
        if sys.modules.get(name) is module and path.is_relative_to(root)
    }


def load_candidate_paths(
    candidate_paths: Iterable[str | os.PathLike[str]],
    *,
    project_root: str | os.PathLike[str] | None = None,
) -> list[CandidateEntry]:
    """Import candidate modules from operator-supplied paths inside ``project_root``.

    Every path (and every discovered ``.py`` file) must resolve inside
    ``project_root``; escaping via ``..`` or symlinks raises :class:`ValueError`.
    """
    root = Path(project_root if project_root is not None else Path.cwd()).resolve()
    if not root.is_dir():
        raise ValueError(
            f"Candidate project_root {str(root)!r} does not exist or is not a directory"
        )

    files = candidate_files(candidate_paths, project_root=root)
    if not files:
        return list_candidates()

    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)

    for py_file in files:
        _import_file_under_root(py_file, root)
    loaded_study_sources(root)  # note what was loaded, before a file can change

    # Normalise origins relative to root when possible for clear error/report text.
    for name, entry in list(_CANDIDATES.items()):
        origin_path = Path(entry.origin)
        resolved_origin = (
            origin_path.resolve()
            if origin_path.is_absolute() or origin_path.exists()
            else None
        )
        if resolved_origin is not None:
            try:
                rel_origin = str(resolved_origin.relative_to(root))
            except ValueError:
                rel_origin = entry.origin
            if rel_origin != entry.origin:
                updated = CandidateEntry(
                    name=entry.name,
                    spec=entry.spec,
                    callable=entry.callable,
                    origin=rel_origin,
                    note=entry.note,
                )
                _CANDIDATES[name] = updated
                meta = getattr(entry.callable, "__candidate__", None)
                if isinstance(meta, dict):
                    meta["origin"] = rel_origin

    return list_candidates()


def format_candidates_report(
    entries: Sequence[CandidateEntry] | None = None,
) -> str:
    """Format a human-readable promotion report for loaded candidates."""
    items = list(entries) if entries is not None else list_candidates()
    if not items:
        return "No candidates loaded."

    lines = [f"Candidates loaded: {len(items)}"]
    for entry in items:
        inputs_desc = ", ".join(
            f"{k}: {v}" for k, v in entry.spec.inputs.items()
        )
        if isinstance(entry.spec.outputs, Mapping):
            outputs_desc = (
                "{"
                + ", ".join(f"{k}: {v}" for k, v in entry.spec.outputs.items())
                + "}"
            )
        else:
            outputs_desc = str(entry.spec.outputs)
        lines.append(f"- {entry.name} (origin: {entry.origin})")
        lines.append(
            f"  spec: effect={entry.spec.effect}; "
            f"inputs=({inputs_desc}) -> {outputs_desc}"
        )
        if entry.note:
            lines.append(f"  note: {entry.note}")
        lines.append(
            "  promotion requires: "
            + "; ".join(entry.promotion_requirements())
        )
    return "\n".join(lines)


__all__ = [
    "CandidateEntry",
    "PROFILE_DEVELOPMENT",
    "Spec",
    "candidate",
    "candidate_compute_entries",
    "candidate_files",
    "candidate_not_admitted_error",
    "clear_candidates",
    "development_resolution_scope",
    "format_candidates_report",
    "get_candidates",
    "list_candidates",
    "load_candidate_paths",
    "loaded_study_sources",
    "resolve_internal_candidate",
    "wrap_for_development_scope",
]
