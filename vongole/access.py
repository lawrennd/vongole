"""Register lynguine's own compute functions (CIP-000F, phase 5).

lynguine has a few functions of its own, such as ``render_liquid``. They stay in lynguine, with
their specs, examples, stored evidence and claims, but are held to the same standard as
vongole's components.

Only functions defined in ``lynguine``, under a name in the access namespace, can be
registered here. This is separate from :func:`vongole.registry.register_component`, whose
import allowlist does not include lynguine.

This differs from vongole's own components in one way. Evidence that is missing or out
of date does not stop registration. The function then has no L1 evidence, so it fails
every policy, and ``evidence_problem`` on its implementation gives the reason. lynguine
decides whether to warn.

vongole does not import lynguine: lynguine calls this module.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from vongole.evidence import attach_stored_l1
from vongole.evidence import digest as digest_mod
from vongole.registry import (
    _REGISTRY,
    AdmissionError,
    ComponentEntry,
    Evidence,
    Implementation,
    Spec,
    _is_bound_method,
    _run_l1_properties,
    _today,
    access_namespace,
    check_spec_signature,
)


def _check_required_arguments(
    name: str, spec: Spec, implementation: Callable[..., Any]
) -> None:
    """Refuse a function that needs something its spec leaves out, such as the engine."""
    undeclared = [
        p.name
        for p in inspect.signature(implementation).parameters.values()
        if p.default is inspect.Parameter.empty
        and p.kind
        not in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
        and p.name not in spec.inputs
    ]
    if undeclared:
        raise AdmissionError(
            f"Refusing {name!r}: it needs {undeclared}, which its spec does not declare"
        )


def register_access_function(
    name: str,
    *,
    spec: Spec,
    implementation: Callable[..., Any],
    examples: Sequence[Mapping[str, Any]],
    stored: Mapping[str, Any] | None = None,
    run_l1: bool = False,
    data_files: Sequence[str] = (),
    context: bool = False,
    l1_call_kwargs: Mapping[str, Any] | None = None,
    provenance: Mapping[str, str] | None = None,
    implementation_version: str = "1",
) -> ComponentEntry:
    """Register one of lynguine's own functions under its reserved name.

    ``stored`` is its record from lynguine's evidence file. ``run_l1`` runs the examples
    instead, and raises if a property fails: use it to make that record, with
    :func:`vongole.evidence.component_evidence_record`.

    ``data_files`` are files in lynguine that change what the function does, as paths
    relative to the package. ``context`` is the flag from lynguine's list of functions:
    one that is given the engine is refused.

    Raises :class:`AdmissionError` if the function cannot be registered at all, but not
    if its stored evidence is missing or out of date.
    """
    package = digest_mod.ACCESS_PACKAGE
    if context:
        raise AdmissionError(f"Refusing {name!r}: it is given the engine")
    if _is_bound_method(implementation):
        raise AdmissionError(f"Refusing {name!r}: bound methods are not admitted")
    if not callable(implementation):
        raise AdmissionError(f"Refusing {name!r}: implementation is not callable")
    module = getattr(implementation, "__module__", "") or ""
    if not digest_mod.in_package(module, package):
        raise AdmissionError(
            f"Refusing {name!r}: it is defined in {module!r}, not in {package!r}"
        )
    if name not in access_namespace():
        raise AdmissionError(
            f"Refusing {name!r}: it is not a name reserved for {package!r}"
        )
    if name in _REGISTRY:
        raise AdmissionError(f"Name collision: {name!r} is already admitted")
    spec.validate()
    check_spec_signature(name, spec, implementation)
    _check_required_arguments(name, spec, implementation)
    files = tuple(sorted(set(data_files)))
    # Fails now if the source or a data file cannot be found.
    digest_mod.implementation_digest(implementation, files)

    evidence = [
        Evidence(
            level="L0",
            gate_id="spec-signature",
            gate_version="1",
            recorded=_today(),
            artefact=f"spec@{spec.version}",
        )
    ]
    problem = ""
    if run_l1:
        _run_l1_properties(
            name, spec, implementation, examples, call_kwargs=l1_call_kwargs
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
    elif stored is None:
        problem = f"No stored evidence for {name!r}"
    else:
        try:
            evidence.append(
                attach_stored_l1(
                    name,
                    implementation=implementation,
                    spec=spec,
                    examples=examples,
                    stored=stored,
                    data_files=files,
                    remedy=f"record it again in {package}",
                )
            )
        except ValueError as exc:  # AdmissionError, or a malformed record.
            problem = str(exc)

    entry = ComponentEntry(
        name=name,
        spec=spec,
        implementations=[
            Implementation(
                kind="python",
                callable=implementation,
                version=implementation_version,
                provenance=dict(provenance or {}),
                evidence=evidence,
                module=module,
                data_files=files,
                evidence_problem=problem,
            )
        ],
        access=True,
    )
    _REGISTRY[name] = entry
    return entry
