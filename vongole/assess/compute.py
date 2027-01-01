"""Assessment compute for vongole.

Extends lynguine's engine with a verified component registry (CIP-0001).
"""

from __future__ import annotations

import inspect
import os
from collections.abc import Callable, Iterable, Mapping
from typing import TYPE_CHECKING, Any, override

import lynguine.assess.compute

from vongole.candidates import (
    PROFILE_DEVELOPMENT,
    candidate_compute_entries,
    candidate_not_admitted_error,
    get_candidates,
    load_candidate_paths,
    wrap_for_development_scope,
)
from vongole.registry import admitted_compute_entries, get_registry
from vongole.seeds import load_seeds

if TYPE_CHECKING:
    from lynguine.assess.data import CustomDataFrame

PROFILE_RESTRICTED = "restricted"
PROFILE_UNRESTRICTED = "unrestricted"
VALID_PROFILES = frozenset(
    {PROFILE_RESTRICTED, PROFILE_UNRESTRICTED, PROFILE_DEVELOPMENT}
)


def _interface_has_key(interface: Any, key: str) -> bool:
    if isinstance(interface, Mapping):
        return key in interface
    try:
        return key in interface
    except (TypeError, KeyError):
        return False


def _profile_from_interface(interface: Any, explicit: str | None) -> str:
    if _interface_has_key(interface, "candidate_paths"):
        raise ValueError(
            "candidate_paths cannot be set in interface configuration; "
            "pass operator candidate_paths=... at engine/server start"
        )
    iface_profile: str | None = None
    if _interface_has_key(interface, "compute_profile"):
        iface_profile = str(interface["compute_profile"])
    if explicit is None and iface_profile == PROFILE_DEVELOPMENT:
        raise ValueError(
            "compute_profile='development' cannot be enabled from page/interface "
            "configuration; select it explicitly via operator flags or harness"
        )
    if explicit is not None:
        return explicit
    if iface_profile is not None:
        return iface_profile
    return PROFILE_UNRESTRICTED


class Compute(lynguine.assess.compute.Compute):
    """Verified-registry compute engine with restricted, unrestricted, and development profiles.

    Under ``compute_profile="restricted"``, only lynguine access compute plus
    vongole-admitted names resolve. Under ``compute_profile="development"``,
    operator-loaded candidates also resolve and their invocations are recorded
    in :meth:`candidates_used`.
    """

    @override
    def __init__(
        self,
        interface: Any,
        compute_profile: str | None = None,
        *,
        load_seed_components: bool = True,
        minimum_evidence: str = "L1",
        candidate_paths: Iterable[str | os.PathLike[str]] | None = None,
        project_root: str | os.PathLike[str] | None = None,
    ) -> None:
        profile = _profile_from_interface(interface, compute_profile)
        if profile not in VALID_PROFILES:
            raise ValueError(
                f"Unknown compute_profile {profile!r}; "
                f"expected one of {sorted(VALID_PROFILES)}"
            )
        if candidate_paths is not None and profile != PROFILE_DEVELOPMENT:
            raise ValueError(
                "candidate_paths is only valid when compute_profile='development'"
            )
        self._compute_profile = profile
        self._minimum_evidence = minimum_evidence
        self._candidates_used: list[str] = []
        if load_seed_components:
            load_seeds()
        if profile == PROFILE_DEVELOPMENT and candidate_paths is not None:
            load_candidate_paths(candidate_paths, project_root=project_root)
        super().__init__(
            interface,
            compute_profile=profile,
            minimum_evidence=minimum_evidence,
            candidate_paths=None,
            project_root=project_root,
        ) if "candidate_paths" in inspect.signature(
            lynguine.assess.compute.Compute.__init__
        ).parameters else super().__init__(interface)

    def _record_candidate_used(self, name: str) -> None:
        if name not in self._candidates_used:
            self._candidates_used.append(name)

    @override
    def candidates_used(self) -> list[str]:
        """Return candidate names resolved during this engine's lifetime."""
        parent_fn = getattr(super(), "candidates_used", None)
        merged = list(self._candidates_used)
        if callable(parent_fn):
            for name in parent_fn():
                if name not in merged:
                    merged.append(name)
        return merged

    @property
    @override
    def compute_profile(self) -> str:
        return self._compute_profile

    @override
    def _compute_functions_list(self) -> list[dict]:
        base = super()._compute_functions_list()
        existing = {entry["name"] for entry in base}
        admitted = [
            entry
            for entry in admitted_compute_entries(
                minimum_level=self._minimum_evidence
            )
            if entry["name"] not in existing
        ]
        combined = list(base) + admitted
        if self._compute_profile == PROFILE_DEVELOPMENT:
            seen = {entry["name"] for entry in combined}
            extra = [
                entry
                for entry in candidate_compute_entries(
                    on_invoke=self._record_candidate_used
                )
                if entry["name"] not in seen
            ]
            combined.extend(extra)
        return combined

    @override
    def _restricted_lookup_error(self, function: str, exc: Exception) -> ValueError:
        cand_err = candidate_not_admitted_error(function, self._compute_profile)
        if cand_err is not None:
            return cand_err
        return ValueError(
            f"Function {function!r} is not available under "
            f"compute_profile={self._compute_profile!r} "
            f"(lynguine access ∪ vongole-admitted only; "
            f"registry_size={len(get_registry())})"
        )

    @override
    def resolve_arg_types(self, fname: str) -> Mapping[str, str] | None:
        """Expose admitted (and under development, candidate) ``Spec.inputs`` for CIP-001F coercion."""
        entry = get_registry().get(fname)
        # Registering one of lynguine's own functions must not change its arguments.
        if entry is not None and not entry.access:
            return dict(entry.spec.inputs)
        if self._compute_profile == PROFILE_DEVELOPMENT:
            cand = get_candidates().get(fname)
            if cand is not None:
                return dict(cand.spec.inputs)
        return None

    @override
    def gcf_(
        self, function: str, data: CustomDataFrame | None
    ) -> Callable[..., Any]:
        """Preserve lynguine's ``gcf_`` signature; annotate restricted and candidate lookups."""
        try:
            func = super().gcf_(function, data)
        except ValueError as exc:
            if self._compute_profile != PROFILE_DEVELOPMENT:
                cand_err = candidate_not_admitted_error(
                    str(function), self._compute_profile
                )
                if cand_err is not None:
                    raise cand_err from exc
            if self._compute_profile == PROFILE_RESTRICTED:
                raise self._restricted_lookup_error(function, exc) from exc
            raise
        if self._compute_profile == PROFILE_DEVELOPMENT:
            is_cand = str(function) in get_candidates()
            return wrap_for_development_scope(
                func,
                on_invoke=self._record_candidate_used,
                candidate_name=str(function) if is_cand else None,
            )
        return func

    @override
    def gca_(self, *args: Any, **kwargs: Any) -> Any:
        """Forward to lynguine ``gca_``; annotate restricted and candidate lookups.

        Parameter list is bound to the installed lynguine engine via
        ``__signature__`` so referia/vongole stay aligned across lynguine
        versions (e.g. with or without ``on_error``).
        """
        try:
            return super().gca_(*args, **kwargs)
        except ValueError as exc:
            function = args[0] if args else kwargs.get("function", "<unknown>")
            if self._compute_profile != PROFILE_DEVELOPMENT:
                cand_err = candidate_not_admitted_error(
                    str(function), self._compute_profile
                )
                if cand_err is not None:
                    raise cand_err from exc
            if self._compute_profile == PROFILE_RESTRICTED:
                raise self._restricted_lookup_error(function, exc) from exc
            raise


# Keep inspect.signature(Compute.gca_) identical to the installed lynguine engine.
# ty: functions accept new attributes, but their type does not declare this one.
Compute.gca_.__signature__ = inspect.signature(  # ty: ignore[missing-attribute]
    lynguine.assess.compute.Compute.gca_
)
