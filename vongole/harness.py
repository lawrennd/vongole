"""Restricted compute harness (CIP-0001 Phase 2d).

Runs admitted components on plain interfaces without a referia dependency.
Recorded-response hooks for ``external`` / LLM components are stubbed for
later ``vongole[llm]`` work.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping, MutableMapping
from dataclasses import dataclass, field
from typing import Any

from vongole.assess.compute import (
    PROFILE_DEVELOPMENT,
    PROFILE_RESTRICTED,
    Compute,
)
from vongole.registry import get_component, get_registry
from vongole.seeds import load_seeds

# In-memory recorded responses for external components (LLM later).
_RECORDED_RESPONSES: MutableMapping[str, Any] = {}


@dataclass
class HarnessResult:
    """Outcome of a restricted harness invocation."""

    name: str
    output: Any
    evidence_level: str | None
    spec_version: str
    implementation_version: str
    profile: str = PROFILE_RESTRICTED


@dataclass
class RecordedResponseStore:
    """Stub store for external-component replay (LLM / network).

    Format (Phase 2d stub): map ``component_name`` → canned return value.
    Refresh policy and LLM-cache interaction are deferred to the llm extra.
    """

    responses: MutableMapping[str, Any] = field(default_factory=dict)

    def record(self, name: str, value: Any) -> None:
        self.responses[name] = value

    def replay(self, name: str) -> Any:
        if name not in self.responses:
            raise KeyError(
                f"No recorded response for external component {name!r}"
            )
        return self.responses[name]


def recorded_responses() -> RecordedResponseStore:
    """Module-level recorded-response store for harness / tests."""
    return RecordedResponseStore(responses=_RECORDED_RESPONSES)


def make_restricted_compute(
    interface: Mapping[str, Any] | None = None,
    **kwargs: Any,
) -> Compute:
    """Construct a ``Compute`` locked to the restricted profile."""
    load_seeds()
    iface: dict[str, Any] = dict(interface or {})
    iface["compute_profile"] = PROFILE_RESTRICTED
    return Compute(iface, compute_profile=PROFILE_RESTRICTED, **kwargs)


def make_development_compute(
    interface: Mapping[str, Any] | None = None,
    *,
    candidate_paths: Iterable[str | os.PathLike[str]] = (),
    project_root: str | os.PathLike[str] | None = None,
    **kwargs: Any,
) -> Compute:
    """Construct a ``Compute`` under the ``development`` profile (CIP-000A).

    Loads candidates from operator-supplied ``candidate_paths`` confined to
    ``project_root`` (defaults to ``Path.cwd()``).
    """
    load_seeds()
    iface: dict[str, Any] = dict(interface or {})
    iface.pop("compute_profile", None)
    return Compute(
        iface,
        compute_profile=PROFILE_DEVELOPMENT,
        candidate_paths=list(candidate_paths),
        project_root=project_root,
        **kwargs,
    )


def run_restricted(
    name: str,
    /,
    **kwargs: Any,
) -> HarnessResult:
    """Call an admitted component directly under restricted assumptions.

    This is the fixture-store / pure-core path: no referia, no DataFrame
    required. YAML/frame resolution still goes through ``Compute.run``.
    """
    load_seeds()
    if name not in get_registry():
        raise ValueError(
            f"Function {name!r} is not available under "
            f"compute_profile={PROFILE_RESTRICTED!r} "
            "(not admitted to vongole registry)"
        )
    entry = get_component(name)
    if entry.spec.effect == "external":
        store = recorded_responses()
        if name in store.responses:
            out = store.replay(name)
        else:
            out = entry.primary().callable(**kwargs)
    else:
        out = entry.primary().callable(**kwargs)
    impl = entry.primary()
    return HarnessResult(
        name=name,
        output=out,
        evidence_level=entry.highest_evidence_level(),
        spec_version=entry.spec.version,
        implementation_version=impl.version,
    )


def available_names(compute: Compute | None = None) -> list[str]:
    """List callable names under a (default restricted) compute instance."""
    engine = compute or make_restricted_compute()
    return [entry["name"] for entry in engine._compute_functions_list()]


def assert_rejects_unknown(name: str = "__vongole_not_admitted__") -> None:
    """Assert restricted compute fails closed on an unknown name."""
    compute = make_restricted_compute()
    try:
        compute.gcf_(name, data=None)
    except ValueError as exc:
        if PROFILE_RESTRICTED not in str(exc) and "not found" not in str(exc).lower():
            raise AssertionError(
                f"Expected restricted-profile error, got: {exc}"
            ) from exc
        return
    raise AssertionError(f"Expected failure for unknown name {name!r}")
