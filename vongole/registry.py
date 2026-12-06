"""Verified component admission registry (CIP-0001 / CIP-0007 Phase 2b).

Separates identity, spec, implementation(s), and evidence. Initial gates are
L0 (declared machine-readable spec) and L1 (executable properties). L2–L4 are
extension points only.
"""

from __future__ import annotations

import inspect
import types
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Callable, Iterable, Mapping, MutableMapping, Sequence

EFFECT_CLASSES = frozenset(
    {"pure", "pure-seeded", "state-passing", "read-io", "external"}
)
ARG_MODES = frozenset(
    {"args", "row_args", "column_args", "subseries_args", "view_args", "function_args"}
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

    def primary(self) -> Implementation:
        if not self.implementations:
            raise AdmissionError(f"Component {self.name!r} has no implementations")
        return self.implementations[0]

    def highest_evidence_level(self) -> str | None:
        levels = [
            impl.highest_evidence_level()
            for impl in self.implementations
            if impl.highest_evidence_level() is not None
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


def lynguine_access_names() -> frozenset[str]:
    """Names already owned by lynguine access compute (must not be shadowed)."""
    import lynguine.assess.compute

    compute = lynguine.assess.compute.Compute({})
    return frozenset(entry["name"] for entry in compute._compute_functions_list())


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
    return datetime.now(timezone.utc).date()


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
    context: bool = False,
    allow_shadow_lynguine: bool = False,
) -> ComponentEntry:
    """Admit a free-function assessment component.

    Records L0 evidence on success. When ``examples`` are provided, runs
    declared properties and records L1 evidence as well.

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
            gate_id="declared-spec",
            gate_version="1",
            recorded=_today(),
            artefact=f"spec@{spec.version}",
        )
    ]

    if examples is not None:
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
        kwargs = {k: example[k] for k in input_names if k in example}
        missing = set(input_names) - set(kwargs)
        if missing:
            raise AdmissionError(
                f"Example {i} for {name!r} missing inputs {sorted(missing)}"
            )
        out = implementation(**kwargs, **extra)
        check_kwargs = dict(kwargs)
        for prop in spec.properties:
            try:
                ok = prop.check(*[check_kwargs[k] for k in input_names], out)
            except TypeError:
                ok = prop.check(**check_kwargs, out=out)
            if not ok:
                raise AdmissionError(
                    f"L1 property {prop.name!r} failed for {name!r} on example {i}"
                )


def admitted_compute_entries(
    *,
    minimum_level: str = "L0",
) -> list[dict[str, Any]]:
    """Emit lynguine-compatible compute registry dicts for admitted components."""
    min_rank = LEVEL_RANK[minimum_level]
    entries: list[dict[str, Any]] = []
    for name, component in sorted(_REGISTRY.items()):
        level = component.highest_evidence_level()
        if level is None or LEVEL_RANK[level] < min_rank:
            continue
        impl = component.primary()
        entries.append(
            {
                "name": name,
                "function": impl.callable,
                "context": False,
                "default_args": {},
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
