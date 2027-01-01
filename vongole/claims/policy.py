"""An operator's policy: which claims a pipeline's components need (CIP-000F).

A policy is a TOML file. Anything in it that is not understood stops it loading,
because a setting that was silently ignored would make the policy weaker than it looks.

With ``allowed_signers``, a claim counts only if its manifest is signed by somebody the
policy trusts for that claim. Without it, claims are taken as unsigned.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from vongole.claims import BASES, ClaimError, canonical_json, check_claim_name
from vongole.claims.signing import AllowedSigners, load_allowed_signers

MODES = frozenset({"report", "enforce"})

_NOT_YET = {
    "admit_from": "organisation packages are not supported yet",
}
_UNQUOTED_DOMAIN = re.compile(r"^\s*\[\s*require\s*\.\s*[^\"'\]\n]*/", re.MULTILINE)
_QUOTES_HINT = (
    "a claim name with a domain needs quotes, as in "
    '[require."example.org/approved-for-exams"]'
)


class PolicyError(ClaimError):
    """Raised when a policy is not acceptable."""


@dataclass(frozen=True)
class Requirement:
    """One claim that every component must carry, and what makes it acceptable.

    ``independent_review`` applies to ``reviewed`` claims: the author and the reviewer
    must be different people. ``match_packages`` needs the package versions recorded
    with the claim to be those installed now. ``signers`` are the identities trusted for
    this claim, from the policy's ``allowed_signers``.
    """

    claim: str
    basis: tuple[str, ...]
    independent_review: bool = False
    max_age_days: int | None = None
    match_packages: bool = False
    signers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        try:
            check_claim_name(self.claim)
        except ClaimError as exc:
            raise PolicyError(f"{exc}; {_QUOTES_HINT}") from exc
        where = f"required claim {self.claim!r}"
        if not isinstance(self.basis, tuple) or not self.basis:
            raise PolicyError(f"{where}: basis must list at least one basis")
        for basis in self.basis:
            if basis == "enforced":
                raise PolicyError(
                    f"{where}: basis 'enforced' is reserved and not available yet"
                )
            if not isinstance(basis, str) or basis not in BASES:
                raise PolicyError(
                    f"{where}: unknown basis {basis!r}; expected one of {sorted(BASES)}"
                )
        if len(set(self.basis)) != len(self.basis):
            raise PolicyError(f"{where}: basis has a repeated entry")
        for name in ("independent_review", "match_packages"):
            if not isinstance(getattr(self, name), bool):
                raise PolicyError(f"{where}: {name} must be true or false")
        if self.independent_review and "reviewed" not in self.basis:
            raise PolicyError(
                f"{where}: independent_review has no effect unless basis includes "
                "'reviewed'"
            )
        if self.independent_review and "declared" in self.basis:
            raise PolicyError(
                f"{where}: independent_review has no effect while basis accepts "
                "'declared', because anyone's word would do"
            )
        if self.max_age_days is not None and (
            type(self.max_age_days) is not int or self.max_age_days < 1
        ):
            raise PolicyError(f"{where}: max_age_days must be a whole number above 0")
        if not isinstance(self.signers, tuple) or not all(
            isinstance(signer, str) and signer for signer in self.signers
        ):
            raise PolicyError(f"{where}: signers must be a list of names")
        if len(set(self.signers)) != len(self.signers):
            raise PolicyError(f"{where}: signers has a repeated entry")


@dataclass(frozen=True)
class Policy:
    """What an operator requires of every component."""

    name: str
    version: str
    mode: str
    require: tuple[Requirement, ...]
    allowed_signers: AllowedSigners | None = None

    def __post_init__(self) -> None:
        for name in ("name", "version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise PolicyError(f"{name} must be text in quotes, and not empty")
        if not isinstance(self.mode, str) or self.mode not in MODES:
            raise PolicyError(
                f"unknown mode {self.mode!r}; expected one of {sorted(MODES)}"
            )
        if not self.require:
            raise PolicyError("a policy must require at least one claim")
        names = [requirement.claim for requirement in self.require]
        if len(set(names)) != len(names):
            raise PolicyError("a claim is required more than once")
        for requirement in self.require:
            self._check_signers(requirement)

    def _check_signers(self, requirement: Requirement) -> None:
        where = f"required claim {requirement.claim!r}"
        if self.allowed_signers is None:
            if requirement.signers:
                raise PolicyError(f"{where}: signers needs allowed_signers to be set")
            return
        if not requirement.signers:
            raise PolicyError(
                f"{where}: signers is missing. With allowed_signers, every required "
                "claim must say whom it trusts"
            )
        if unknown := sorted(
            set(requirement.signers) - self.allowed_signers.identities
        ):
            raise PolicyError(f"{where}: signers {unknown} are not in allowed_signers")

    def digest(self) -> str:
        """SHA-256 of the settings, and of the keys trusted.

        Layout and comments in the files do not matter.
        """
        content: dict[str, Any] = {
            "name": self.name,
            "version": self.version,
            "mode": self.mode,
            "require": {
                requirement.claim: {
                    "basis": sorted(requirement.basis),
                    "independent_review": requirement.independent_review,
                    "max_age_days": requirement.max_age_days,
                    "match_packages": requirement.match_packages,
                }
                for requirement in self.require
            },
        }
        if self.allowed_signers is not None:
            content["allowed_signers_sha256"] = self.allowed_signers.digest()
            for requirement in self.require:
                content["require"][requirement.claim]["signers"] = sorted(
                    requirement.signers
                )
        return hashlib.sha256(canonical_json(content)).hexdigest()


def _check_keys(raw: Mapping[str, Any], known: set[str], where: str) -> None:
    for key in raw:
        if key in _NOT_YET:
            raise PolicyError(f"{where}{key!r} cannot be used: {_NOT_YET[key]}")
    if unknown := sorted(set(raw) - known):
        raise PolicyError(f"{where}unknown settings {unknown}")


def _parse_requirement(claim: str, raw: Any) -> Requirement:
    try:
        check_claim_name(claim)
    except ClaimError as exc:
        raise PolicyError(f"{exc}; {_QUOTES_HINT}") from exc
    where = f"required claim {claim!r}: "
    if not isinstance(raw, dict):
        raise PolicyError(f"{where}expected a table of settings")
    _check_keys(raw, {f.name for f in fields(Requirement)} - {"claim"}, where)
    if not isinstance(raw.get("basis"), list):
        raise PolicyError(f"{where}basis must be a list, such as ['reviewed']")
    settings: dict[str, Any] = {**raw, "basis": tuple(raw["basis"])}
    if "signers" in raw:
        if not isinstance(raw["signers"], list) or not raw["signers"]:
            raise PolicyError(f"{where}signers must be a list with at least one name")
        settings["signers"] = tuple(raw["signers"])
    return Requirement(claim=claim, **settings)


def parse_policy(text: str, directory: Path = Path()) -> Policy:
    """Read a policy from TOML text. ``allowed_signers`` is relative to ``directory``."""
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        hint = f"; {_QUOTES_HINT}" if _UNQUOTED_DOMAIN.search(text) else ""
        raise PolicyError(f"not valid TOML: {exc}{hint}") from exc
    known = {f.name for f in fields(Policy)}
    _check_keys(raw, known, "")
    if missing := sorted(known - {"allowed_signers"} - set(raw)):
        raise PolicyError(f"missing settings {missing}")
    if not isinstance(raw["require"], dict):
        raise PolicyError("require must be a table of claims")
    allowed = None
    if "allowed_signers" in raw:
        name = raw["allowed_signers"]
        if not isinstance(name, str) or not name.strip():
            raise PolicyError("allowed_signers must be a file name")
        try:
            allowed = load_allowed_signers(directory / name)
        except ClaimError as exc:
            raise PolicyError(str(exc)) from exc
    return Policy(
        name=raw["name"],
        version=raw["version"],
        mode=raw["mode"],
        require=tuple(
            _parse_requirement(claim, settings)
            for claim, settings in raw["require"].items()
        ),
        allowed_signers=allowed,
    )


def load_policy(path: str | Path) -> Policy:
    """Read a policy file. The operator chooses the path; a page never does."""
    try:
        return parse_policy(Path(path).read_text(encoding="utf-8"), Path(path).parent)
    except (OSError, UnicodeDecodeError, PolicyError) as exc:
        raise PolicyError(f"Cannot use policy {path}: {exc}") from exc
