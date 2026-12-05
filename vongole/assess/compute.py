"""Assessment compute for vongole.

Extends lynguine's engine with a verified component registry (CIP-0001).
"""

from __future__ import annotations

from typing import Any, Mapping

import lynguine.assess.compute

from vongole.registry import admitted_compute_entries, get_registry
from vongole.seeds import load_seeds

PROFILE_RESTRICTED = "restricted"
PROFILE_UNRESTRICTED = "unrestricted"
VALID_PROFILES = frozenset({PROFILE_RESTRICTED, PROFILE_UNRESTRICTED})


def _profile_from_interface(interface: Any, explicit: str | None) -> str:
    if explicit is not None:
        return explicit
    if isinstance(interface, Mapping) and "compute_profile" in interface:
        return str(interface["compute_profile"])
    # lynguine Interface may behave like a mapping
    try:
        if "compute_profile" in interface:
            return str(interface["compute_profile"])
    except (TypeError, KeyError):
        pass
    return PROFILE_UNRESTRICTED


class Compute(lynguine.assess.compute.Compute):
    """Verified-registry compute engine with optional restricted profile.

    Under ``compute_profile="restricted"``, only lynguine access compute plus
    vongole-admitted names resolve. Unknown names fail closed (inherited
    lookup error, annotated with the profile).
    """

    def __init__(
        self,
        interface: Any,
        compute_profile: str | None = None,
        *,
        load_seed_components: bool = True,
        minimum_evidence: str = "L1",
    ) -> None:
        profile = _profile_from_interface(interface, compute_profile)
        if profile not in VALID_PROFILES:
            raise ValueError(
                f"Unknown compute_profile {profile!r}; "
                f"expected one of {sorted(VALID_PROFILES)}"
            )
        self._compute_profile = profile
        self._minimum_evidence = minimum_evidence
        if load_seed_components:
            load_seeds()
        super().__init__(interface)

    @property
    def compute_profile(self) -> str:
        return self._compute_profile

    def _compute_functions_list(self) -> list[dict]:
        base = super()._compute_functions_list()
        # Restricted and unrestricted both expose admitted vongole names.
        # App-local parallel admission is not present in this package; the
        # profile still matters for error messaging and future sole-mode.
        admitted = admitted_compute_entries(minimum_level=self._minimum_evidence)
        return list(base) + admitted

    def _restricted_lookup_error(self, function: str, exc: Exception) -> ValueError:
        return ValueError(
            f"Function {function!r} is not available under "
            f"compute_profile={self._compute_profile!r} "
            f"(lynguine access ∪ vongole-admitted only; "
            f"registry_size={len(get_registry())})"
        )

    def gcf_(self, function, data):
        """Preserve lynguine's ``gcf_`` signature; annotate restricted lookups."""
        try:
            return super().gcf_(function, data)
        except ValueError as exc:
            if self._compute_profile == PROFILE_RESTRICTED:
                raise self._restricted_lookup_error(function, exc) from exc
            raise

    def gca_(
        self,
        function,
        field=None,
        refresh=False,
        args={},
        row_args={},
        view_args={},
        function_args={},
        subseries_args={},
        column_args={},
        mode=None,
        separator=None,
    ):
        """Preserve lynguine's ``gca_`` signature; annotate restricted lookups."""
        try:
            return super().gca_(
                function,
                field=field,
                refresh=refresh,
                args=args,
                row_args=row_args,
                view_args=view_args,
                function_args=function_args,
                subseries_args=subseries_args,
                column_args=column_args,
                mode=mode,
                separator=separator,
            )
        except ValueError as exc:
            if self._compute_profile == PROFILE_RESTRICTED:
                raise self._restricted_lookup_error(function, exc) from exc
            raise
