"""An operator's policy: which claims a pipeline's components need (CIP-000F).

A policy is a TOML file. Anything in it that is not understood stops it loading,
because a setting that was silently ignored would make the policy weaker than it looks.

Signatures are not checked yet, so a policy that names signers is refused.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Mapping

from vongole.claims import BASES, ClaimError, canonical_json, check_claim_name

MODES = frozenset({"report", "enforce"})

_NOT_YET = {
    "signers": "signatures are not checked yet",
    "allowed_signers": "signatures are not checked yet",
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
    with the claim to be those installed now.
    """

    claim: str
    basis: tuple[str, ...]
    independent_review: bool = False
    max_age_days: int | None = None
    match_packages: bool = False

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


@dataclass(frozen=True)
class Policy:
    """What an operator requires of every component."""

    name: str
    version: str
    mode: str
    require: tuple[Requirement, ...]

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

    def digest(self) -> str:
        """SHA-256 of the settings. Layout and comments in the file do not matter."""
        content = {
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
    return Requirement(claim=claim, **settings)


def parse_policy(text: str) -> Policy:
    """Read a policy from TOML text."""
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        hint = f"; {_QUOTES_HINT}" if _UNQUOTED_DOMAIN.search(text) else ""
        raise PolicyError(f"not valid TOML: {exc}{hint}") from exc
    known = {f.name for f in fields(Policy)}
    _check_keys(raw, known, "")
    if missing := sorted(known - set(raw)):
        raise PolicyError(f"missing settings {missing}")
    if not isinstance(raw["require"], dict):
        raise PolicyError("require must be a table of claims")
    return Policy(
        name=raw["name"],
        version=raw["version"],
        mode=raw["mode"],
        require=tuple(
            _parse_requirement(claim, settings)
            for claim, settings in raw["require"].items()
        ),
    )


def load_policy(path: str | Path) -> Policy:
    """Read a policy file. The operator chooses the path; a page never does."""
    try:
        return parse_policy(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, PolicyError) as exc:
        raise PolicyError(f"Cannot use policy {path}: {exc}") from exc
