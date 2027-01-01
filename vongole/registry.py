"""Verified component admission registry (CIP-0001 / CIP-0007 Phase 2b).

Separates identity, spec, implementation(s), and evidence. Initial gates are
L0 (declared machine-readable spec) and L1 (executable properties). L2–L4 are
extension points only.
"""

from __future__ import annotations

import functools
import inspect
import math
import types
from collections.abc import Callable, Iterable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any

EFFECT_CLASSES = frozenset(
    {"pure", "pure-seeded", "state-passing", "read-io", "external"}
)
ARG_MODES = frozenset(
    {"args", "row_args", "column_args", "subseries_args", "view_args", "function_args"}
)
SCALAR_INPUT_TYPES = frozenset(
    {"int", "integer", "float", "number", "bool", "boolean"}
)
EVIDENCE_LEVELS = ("L0", "L1", "L2", "L3", "L4")
LEVEL_RANK = {level: i for i, level in enumerate(EVIDENCE_LEVELS)}

# Modules whose free functions may be admitted as python implementations.
_IMPORT_ALLOWLIST_PREFIXES = (
    "vongole.",
    "builtins",
)


class AdmissionError(ValueError):
    """Raised when a component cannot be admitted."""


@dataclass(frozen=True)
class Property:
    """Executable property bridging L1 tests toward later formal statements."""

    name: str
    check: Callable[..., bool]
    description: str = ""


@dataclass(frozen=True)
class Spec:
    """Stable component boundary: inputs, outputs, effect class, properties."""

    inputs: Mapping[str, str]
    outputs: str | Mapping[str, str]
    effect: str
    arg_modes: Sequence[str] = ("args", "row_args")
    properties: Sequence[Property] = ()
    extra: str | None = None
    version: str = "1"
    science_facing: bool = False
    spec_signoff: str | None = None

    def validate(self) -> None:
        if self.effect not in EFFECT_CLASSES:
            raise AdmissionError(
                f"Unknown effect class {self.effect!r}; "
                f"expected one of {sorted(EFFECT_CLASSES)}"
            )
        unknown_modes = set(self.arg_modes) - ARG_MODES
        if unknown_modes:
            raise AdmissionError(
                f"Unknown arg_modes {sorted(unknown_modes)}; "
                f"expected subset of {sorted(ARG_MODES)}"
            )
        if not self.inputs:
            raise AdmissionError("Spec.inputs must declare at least one input")
        if self.science_facing and not self.spec_signoff:
            raise AdmissionError(
                "Science-facing specs require human spec_signoff"
            )


@dataclass(frozen=True)
class Evidence:
    """One gate result for an implementation."""

    level: str
    gate_id: str
    gate_version: str
    recorded: date
    artefact: str = ""

    def __post_init__(self) -> None:
        if self.level not in LEVEL_RANK:
            raise AdmissionError(
                f"Unknown evidence level {self.level!r}; "
                f"expected one of {list(EVIDENCE_LEVELS)}"
            )


@dataclass
class Implementation:
    """Replaceable body under a stable spec."""

    kind: str
    callable: Callable[..., Any]
    version: str = "1"
    provenance: Mapping[str, str] = field(default_factory=dict)
    evidence: list[Evidence] = field(default_factory=list)
    module: str = ""
    # Files in the function's package that change what it does (vongole.access).
    data_files: tuple[str, ...] = ()
    # Why stored L1 evidence was not attached. Only vongole.access sets this.
    evidence_problem: str = ""

    def highest_evidence_level(self) -> str | None:
        if not self.evidence:
            return None
        return max(self.evidence, key=lambda e: LEVEL_RANK[e.level]).level


@dataclass
class ComponentEntry:
    """Admitted registry entry: identity + spec + implementations."""

    name: str
    spec: Spec
    implementations: list[Implementation] = field(default_factory=list)
    # True for a lynguine access function, registered through vongole.access.
    access: bool = False

    def primary(self) -> Implementation:
        if not self.implementations:
            raise AdmissionError(f"Component {self.name!r} has no implementations")
        return self.implementations[0]

    def highest_evidence_level(self) -> str | None:
        levels = [
            level
            for impl in self.implementations
            if (level := impl.highest_evidence_level()) is not None
        ]
        if not levels:
            return None
        return max(levels, key=lambda level: LEVEL_RANK[level])


_REGISTRY: MutableMapping[str, ComponentEntry] = {}


def clear_registry() -> None:
    """Clear all admissions (test helper)."""
    _REGISTRY.clear()


def get_registry() -> Mapping[str, ComponentEntry]:
    """Return a read-only view of admitted components."""
    return dict(_REGISTRY)


def get_component(name: str) -> ComponentEntry:
    """Return an admitted component or raise :class:`KeyError`."""
    try:
        return _REGISTRY[name]
    except KeyError as exc:
        raise KeyError(
            f"Component {name!r} is not admitted to the vongole registry"
        ) from exc


# Access-namespace names owned by lynguine access compute (CIP-0007).
# lynguine CIP-0021 refreshes this via :func:`set_access_namespace` when the
# engine constructs; the seed list keeps shadow checks working without a
# lynguine install.
_DEFAULT_ACCESS_NAMESPACE: frozenset[str] = frozenset(
    {
        "audit_extract_anonymisation",
        "audit_unit_anonymisation",
        "document_segment",
        "extract_form_fields",
        "extract_paper_frontmatter",
        "extract_references",
        "render_liquid",
        # segment_dialogue_units / stamp_dialogue_doc_ids: CIP-0006 Wave 2 B
        # (assessment-adjacent chatbot/workshop doc_id packing), not access.
        "split_paragraph_units",
        "today",
    }
)

_ACCESS_NAMESPACE: frozenset[str] = _DEFAULT_ACCESS_NAMESPACE


def set_access_namespace(names: Iterable[str]) -> frozenset[str]:
    """Replace the access namespace used for shadow checks (lynguine CIP-0021)."""
    global _ACCESS_NAMESPACE
    _ACCESS_NAMESPACE = frozenset(str(n) for n in names)
    return _ACCESS_NAMESPACE


def access_namespace() -> frozenset[str]:
    """Names reserved for access compute; admissions must not shadow them."""
    return _ACCESS_NAMESPACE


def lynguine_access_names() -> frozenset[str]:
    """Alias for :func:`access_namespace` (compat name).

    Historically probed a live ``lynguine.assess.compute.Compute``. That hard
    import is gone (CIP-0007); lynguine refreshes the namespace when present.
    """
    return access_namespace()


def clear_lynguine_access_name_cache() -> None:
    """Test helper: restore the default access namespace seed."""
    global _ACCESS_NAMESPACE
    _ACCESS_NAMESPACE = _DEFAULT_ACCESS_NAMESPACE


def _is_bound_method(fn: Callable[..., Any]) -> bool:
    if inspect.ismethod(fn) and getattr(fn, "__self__", None) is not None:
        return True
    # types.MethodType covers unbound edge cases; also reject callables that
    # close over an instance via __self__.
    if isinstance(fn, types.MethodType):
        return True
    return False


def _module_allowed(fn: Callable[..., Any]) -> bool:
    module = getattr(fn, "__module__", "") or ""
    if module == "vongole" or module.startswith(_IMPORT_ALLOWLIST_PREFIXES):
        return True
    # Allow lambdas defined in vongole modules during tests only if module set.
    return False


def _today() -> date:
    return datetime.now(UTC).date()


def _should_run_l1() -> bool:
    """True when L1 properties should execute (reverify or missing artefact)."""
    import os

    flag = os.environ.get("VONGOLE_REVERIFY_L1", "").strip().lower()
    if flag in {"1", "true", "yes", "on"}:
        return True
    if flag in {"0", "false", "no", "off"}:
        return False
    # Default: run when no stored evidence artefact is present.
    from vongole.evidence import default_evidence_path, evidence_artefact_present

    return not evidence_artefact_present(default_evidence_path())


def check_spec_signature(
    name: str,
    spec: Spec,
    implementation: Callable[..., Any],
) -> None:
    """L0: every Spec.inputs key must appear on the free-function signature.

    ``**kwargs`` / VAR_KEYWORD satisfies any Spec key (and injectable extras
    such as ``complete=`` that are not Spec inputs).
    """
    try:
        sig = inspect.signature(implementation)
    except (TypeError, ValueError) as exc:
        raise AdmissionError(
            f"Refusing {name!r}: cannot inspect implementation signature ({exc})"
        ) from exc
    params = sig.parameters
    has_var_keyword = any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
    )
    named = {
        p.name
        for p in params.values()
        if p.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        )
    }
    missing = [key for key in spec.inputs if key not in named and not has_var_keyword]
    if missing:
        qual = getattr(implementation, "__qualname__", repr(implementation))
        mod = getattr(implementation, "__module__", "")
        raise AdmissionError(
            f"Refusing {name!r}: Spec.inputs {missing} not in signature "
            f"of {mod}.{qual} (parameters={sorted(named)}; "
            f"var_keyword={'yes' if has_var_keyword else 'no'})"
        )


def register_component(
    name: str,
    *,
    spec: Spec,
    implementation: Callable[..., Any],
    provenance: Mapping[str, str] | None = None,
    kind: str = "python",
    implementation_version: str = "1",
    examples: Sequence[Mapping[str, Any]] | None = None,
    l1_call_kwargs: Mapping[str, Any] | None = None,
    run_l1: bool | None = None,
    stored_l1: Mapping[str, Any] | None = None,
    context: bool = False,
    allow_shadow_lynguine: bool = False,
) -> ComponentEntry:
    """Admit a free-function assessment component.

    Records L0 evidence on success (declared Spec + signature check). When
    ``examples`` are provided and L1 should run, executes properties.
    Otherwise attaches stored L1 evidence when ``stored_l1`` is supplied.

    ``l1_call_kwargs`` are merged into every L1 example call only (e.g. an
    injectable ``complete=`` stub). They are not part of the admitted Spec
    and are not baked into the registered implementation.
    """
    if not name or not isinstance(name, str):
        raise AdmissionError("Component name must be a non-empty string")
    if context:
        raise AdmissionError(
            f"Refusing {name!r}: context-bound callables are not admitted"
        )
    if _is_bound_method(implementation):
        raise AdmissionError(
            f"Refusing {name!r}: bound methods are not admitted; "
            "re-express as a free function with declared inputs"
        )
    if not callable(implementation):
        raise AdmissionError(f"Refusing {name!r}: implementation is not callable")
    if not _module_allowed(implementation):
        module = getattr(implementation, "__module__", "")
        raise AdmissionError(
            f"Refusing {name!r}: implementation module {module!r} "
            "is outside the import allowlist (vongole.*)"
        )

    spec.validate()
    check_spec_signature(name, spec, implementation)

    if name in _REGISTRY:
        raise AdmissionError(f"Name collision: {name!r} is already admitted")

    if not allow_shadow_lynguine and name in lynguine_access_names():
        raise AdmissionError(
            f"Name collision: {name!r} shadows lynguine access compute; "
            "reject or alias with an explicit retirement path"
        )

    evidence = [
        Evidence(
            level="L0",
            gate_id="spec-signature",
            gate_version="1",
            recorded=_today(),
            artefact=f"spec@{spec.version}",
        )
    ]

    # Direct callers (and unit tests): run L1 when examples are given unless
    # stored_l1 is supplied or run_l1 is explicitly False. Seed loading passes
    # run_l1/_should_run_l1() so the artefact path can skip re-execution.
    if examples is not None:
        if stored_l1 is not None and run_l1 is not True:
            from vongole.evidence import attach_stored_higher_gates, attach_stored_l1

            evidence.append(
                attach_stored_l1(
                    name,
                    implementation=implementation,
                    spec=spec,
                    examples=examples,
                    stored=stored_l1,
                )
            )
            evidence.extend(
                attach_stored_higher_gates(name, stored=stored_l1)
            )
        elif run_l1 is False:
            raise AdmissionError(
                f"L1 for {name!r} requires stored_l1 evidence when "
                "run_l1=False (set VONGOLE_REVERIFY_L1=1 to regenerate)"
            )
        else:
            _run_l1_properties(
                name,
                spec,
                implementation,
                examples,
                call_kwargs=l1_call_kwargs,
            )
            evidence.append(
                Evidence(
                    level="L1",
                    gate_id="property-examples",
                    gate_version="1",
                    recorded=_today(),
                    artefact=f"{len(examples)} examples",
                )
            )

    impl = Implementation(
        kind=kind,
        callable=implementation,
        version=implementation_version,
        provenance=dict(provenance or {}),
        evidence=evidence,
        module=getattr(implementation, "__module__", ""),
    )
    entry = ComponentEntry(name=name, spec=spec, implementations=[impl])
    _REGISTRY[name] = entry
    return entry


def attach_implementation(
    name: str,
    *,
    implementation: Callable[..., Any],
    kind: str,
    provenance: Mapping[str, str] | None = None,
    implementation_version: str = "1",
) -> Implementation:
    """Attach an additional implementation under an existing admitted spec."""
    entry = get_component(name)
    if _is_bound_method(implementation) or not _module_allowed(implementation):
        raise AdmissionError(
            f"Refusing additional implementation for {name!r}: "
            "must be an allowlisted free function"
        )
    impl = Implementation(
        kind=kind,
        callable=implementation,
        version=implementation_version,
        provenance=dict(provenance or {}),
        evidence=[
            Evidence(
                level="L0",
                gate_id="declared-spec",
                gate_version="1",
                recorded=_today(),
                artefact=f"attach@{kind}",
            )
        ],
        module=getattr(implementation, "__module__", ""),
    )
    entry.implementations.append(impl)
    return impl


def _run_l1_properties(
    name: str,
    spec: Spec,
    implementation: Callable[..., Any],
    examples: Sequence[Mapping[str, Any]],
    *,
    call_kwargs: Mapping[str, Any] | None = None,
) -> None:
    if not spec.properties:
        raise AdmissionError(
            f"L1 requested for {name!r} but Spec.properties is empty"
        )
    if not examples:
        raise AdmissionError(f"L1 for {name!r} requires at least one example")

    input_names = list(spec.inputs.keys())
    extra = dict(call_kwargs or {})
    overlap = set(extra) & set(input_names)
    if overlap:
        raise AdmissionError(
            f"l1_call_kwargs for {name!r} collide with Spec.inputs: "
            f"{sorted(overlap)}"
        )
    for i, example in enumerate(examples):
        undeclared = set(example) - set(input_names)
        if undeclared:
            raise AdmissionError(
                f"Example {i} for {name!r} has undeclared keys "
                f"{sorted(undeclared)}; Spec.inputs={input_names}. "
                "Pass non-Spec injectables via l1_call_kwargs only."
            )
        missing = set(input_names) - set(example)
        if missing:
            raise AdmissionError(
                f"Example {i} for {name!r} missing inputs {sorted(missing)}"
            )
        kwargs = {k: example[k] for k in input_names}
        out = implementation(**kwargs, **extra)
        for prop in spec.properties:
            ok = _invoke_property_check(prop, input_names, kwargs, out)
            if not ok:
                raise AdmissionError(
                    f"L1 property {prop.name!r} failed for {name!r} on example {i}"
                )


def _invoke_property_check(
    prop: Property,
    input_names: Sequence[str],
    kwargs: Mapping[str, Any],
    out: Any,
) -> bool:
    """Call a property check using its signature; do not swallow check errors."""
    try:
        sig = inspect.signature(prop.check)
    except (TypeError, ValueError):
        return bool(prop.check(*[kwargs[k] for k in input_names], out))
    params = list(sig.parameters.values())
    accepts_var_keyword = any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in params
    )
    if accepts_var_keyword or any(
        p.kind == inspect.Parameter.KEYWORD_ONLY for p in params
    ):
        return bool(prop.check(**dict(kwargs), out=out))
    return bool(prop.check(*[kwargs[k] for k in input_names], out))


def _is_missing_scalar(value: Any) -> bool:
    """True for empty store cells on a scalar input: None, '', scalar NaN, pandas.NA.

    Lists, tuples, mappings, sets, numpy arrays, pandas Series/DataFrames and
    non-empty strings — as well as ``0``, ``False``, ``0.0`` and ``±inf`` — are
    never missing. Avoids importing ``pandas`` in registry core.
    """
    if value is None:
        return True
    if isinstance(value, str):
        return value == ""
    if isinstance(
        value,
        (bool, int, bytes, bytearray, list, tuple, dict, set, frozenset),
    ):
        return False
    if isinstance(value, float):
        return math.isnan(value)
    if getattr(value, "ndim", 0) != 0 or isinstance(value, (Mapping, Sequence)):
        return False
    cls = type(value)
    if cls.__name__ == "NAType" and cls.__module__.startswith("pandas"):
        return True
    if (
        cls.__name__ != "ndarray"
        and cls.__module__.startswith("numpy")
        and hasattr(value, "__float__")
    ):
        try:
            return math.isnan(float(value))
        except (TypeError, ValueError):
            return False
    return False


_WRAPPED_CACHE: dict[
    tuple[tuple[tuple[str, str], ...], Callable[..., Any]], Callable[..., Any]
] = {}


def _omit_missing_defaults(
    spec: Spec,
    fn: Callable[..., Any],
) -> Callable[..., Any]:
    """Wrap ``fn`` so missing scalar kwargs fall back to signature defaults (CIP-000B).

    Cached by ``(spec.inputs, fn)`` so repeated registry emissions do not
    re-inspect signatures per row. Entries with no scalar ``Spec.inputs``
    carrying a Python default return ``fn`` untouched.
    """
    cache_key = (
        tuple(sorted((str(k), str(v)) for k, v in spec.inputs.items())),
        fn,
    )
    cached_fn = _WRAPPED_CACHE.get(cache_key)
    if cached_fn is not None:
        return cached_fn
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        _WRAPPED_CACHE[cache_key] = fn
        return fn
    params = sig.parameters
    guarded = frozenset(
        name
        for name, type_name in spec.inputs.items()
        if str(type_name).strip().lower() in SCALAR_INPUT_TYPES
        and (param := params.get(name)) is not None
        and param.kind
        in (
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        )
        and param.default is not inspect.Parameter.empty
    )
    if not guarded:
        _WRAPPED_CACHE[cache_key] = fn
        return fn

    @functools.wraps(fn)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if kwargs:
            filtered = {
                k: v
                for k, v in kwargs.items()
                if not (k in guarded and _is_missing_scalar(v))
            }
            return fn(*args, **filtered)
        return fn(*args)

    _WRAPPED_CACHE[cache_key] = wrapped
    return wrapped


def admitted_compute_entries(
    *,
    minimum_level: str = "L0",
) -> list[dict[str, Any]]:
    """Emit lynguine-compatible compute registry dicts for admitted components.

    lynguine's own functions are left out, because it already lists them.
    """
    min_rank = LEVEL_RANK[minimum_level]
    entries: list[dict[str, Any]] = []
    for name, component in sorted(_REGISTRY.items()):
        if component.access:
            continue
        level = component.highest_evidence_level()
        if level is None or LEVEL_RANK[level] < min_rank:
            continue
        impl = component.primary()
        entries.append(
            {
                "name": name,
                "function": _omit_missing_defaults(component.spec, impl.callable),
                "context": False,
                "default_args": {},
                "effect": component.spec.effect,
                "version": component.spec.version,
                "docstr": (
                    f"vongole-admitted ({component.spec.effect}); "
                    f"evidence={level}; spec={component.spec.version}"
                ),
            }
        )
    return entries


def ensure_l1(
    name: str,
    examples: Sequence[Mapping[str, Any]],
    *,
    l1_call_kwargs: Mapping[str, Any] | None = None,
) -> Evidence:
    """Run properties for an already-admitted component and record L1 evidence."""
    entry = get_component(name)
    impl = entry.primary()
    _run_l1_properties(
        name,
        entry.spec,
        impl.callable,
        examples,
        call_kwargs=l1_call_kwargs,
    )
    evidence = Evidence(
        level="L1",
        gate_id="property-examples",
        gate_version="1",
        recorded=_today(),
        artefact=f"{len(examples)} examples",
    )
    impl.evidence.append(evidence)
    return evidence
