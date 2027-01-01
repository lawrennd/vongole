"""Claims about admitted components, and the manifest that stores them (CIP-000F).

A claim says that a component has a property, such as ``no-generative-ai``, who says
so, and on what basis. It holds digests of the component's code and spec. When either
changes the claim is *stale* and counts as unknown until somebody renews it.

Claims do not affect loading or running a component. Regenerating evidence does not
touch them.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import re
import tempfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, fields
from datetime import UTC, date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from vongole.claims.import_check import external_imports, llm_client_imports
from vongole.evidence.digest import implementation_digest
from vongole.registry import AdmissionError, ComponentEntry, Spec, get_registry

MANIFEST_FORMAT_VERSION = 1

NO_GENERATIVE_AI = "no-generative-ai"
LOCAL_ONLY = "local-only"
DETERMINISTIC = "deterministic"
INITIAL_CLAIMS = frozenset({NO_GENERATIVE_AI, LOCAL_ONLY, DETERMINISTIC})

# ``enforced`` is reserved in CIP-000F: nothing provides it yet.
BASES = frozenset({"declared", "reviewed", "tested"})

# An organisation's own claim: a domain it controls, then a name.
_ORGANISATION_CLAIM = re.compile(
    r"[a-z0-9-]+(\.[a-z0-9-]+)+/[a-z0-9]([a-z0-9._-]*[a-z0-9])?"
)
_SHA256 = re.compile(r"[0-9a-f]{64}")
_NOT_INSTALLED = "not installed"

Manifest = Mapping[str, tuple["Claim", ...]]


class ClaimError(ValueError):
    """Raised when a claim or manifest is not acceptable."""


def check_claim_name(name: str) -> None:
    """Refuse a name that is neither an initial claim nor under a domain."""
    if name not in INITIAL_CLAIMS and not _ORGANISATION_CLAIM.fullmatch(name):
        raise ClaimError(
            f"unknown claim {name!r}; expected one of "
            f"{sorted(INITIAL_CLAIMS)}, or a name under a domain such as "
            "'example.org/approved-for-exams'"
        )


@dataclass(frozen=True)
class Claim:
    """One statement about one component.

    ``author`` is whoever makes the claim. ``check`` describes the check behind a
    ``tested`` claim. ``packages`` records versions for information only.
    """

    name: str
    basis: str
    author: str
    date: str
    implementation_sha256: str
    spec_sha256: str
    note: str = ""
    reviewer: str | None = None
    check: Mapping[str, Any] | None = None
    packages: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("name", "basis", "author", "date", "note"):
            if not isinstance(getattr(self, name), str):
                raise ClaimError(f"{name} must be a string")
        check_claim_name(self.name)
        if self.basis == "enforced":
            raise ClaimError("basis 'enforced' is reserved and not available yet")
        if self.basis not in BASES:
            raise ClaimError(
                f"unknown basis {self.basis!r}; expected one of {sorted(BASES)}"
            )
        if not self.author.strip():
            raise ClaimError("author is missing")
        try:
            parsed = date.fromisoformat(self.date)
        except ValueError:
            parsed = None
        if parsed is None or parsed.isoformat() != self.date:
            raise ClaimError(f"date {self.date!r} is not in the form YYYY-MM-DD")
        for name in ("implementation_sha256", "spec_sha256"):
            value = getattr(self, name)
            if not isinstance(value, str) or not _SHA256.fullmatch(value):
                raise ClaimError(f"{name} is not a SHA-256 digest")
        if self.basis == "reviewed":
            if not isinstance(self.reviewer, str) or not self.reviewer.strip():
                raise ClaimError("a reviewed claim needs a reviewer")
        elif self.reviewer is not None:
            raise ClaimError(f"a {self.basis} claim cannot have a reviewer")
        if self.basis == "tested":
            if not isinstance(self.check, Mapping) or not {"id", "version"} <= set(
                self.check
            ):
                raise ClaimError("a tested claim needs a check with an id and version")
        elif self.check is not None:
            raise ClaimError(f"a {self.basis} claim cannot have a check")
        if not isinstance(self.packages, Mapping) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in self.packages.items()
        ):
            raise ClaimError("packages must map names to versions")

    def to_dict(self) -> dict[str, Any]:
        """JSON form, without the optional fields that are not set."""
        out = {f.name: getattr(self, f.name) for f in fields(self)}
        return {k: v for k, v in out.items() if v is not None}


@dataclass(frozen=True)
class ClaimStatus:
    """Whether a stored claim applies to the installed code.

    ``state`` is ``current``, ``stale`` (code or spec changed) or ``refused`` (it
    should not have been recorded). Only ``current`` claims count.
    """

    component: str
    claim: Claim
    state: str
    reason: str = ""


# --- Manifest ---------------------------------------------------------------


def default_manifest_path() -> Path:
    return Path(__file__).resolve().parent / "manifest.json"


def signature_path(path: Path | None = None) -> Path:
    """Where the signature of a manifest is kept."""
    target = path or default_manifest_path()
    return target.with_name(f"{target.name}.sig")


def canonical_json(value: Any) -> bytes:
    """The one byte form of ``value`` used for digests."""
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out = dict(pairs)
    if len(out) != len(pairs):
        keys = [key for key, _ in pairs]
        repeated = sorted({key for key in keys if keys.count(key) > 1})
        raise ClaimError(f"Malformed claims manifest: repeated keys {repeated}")
    return out


def _parse_claim(raw: Any) -> Claim:
    if not isinstance(raw, dict):
        raise ClaimError("expected a mapping")
    known = {f.name for f in fields(Claim)}
    required = {
        "name",
        "basis",
        "author",
        "date",
        "implementation_sha256",
        "spec_sha256",
    }
    if unknown := sorted(set(raw) - known):
        raise ClaimError(f"unknown fields {unknown}")
    if missing := sorted(required - set(raw)):
        raise ClaimError(f"missing fields {missing}")
    return Claim(**raw)


def _check_unique(component: str, claims: Iterable[Claim]) -> None:
    seen: set[tuple[str, str]] = set()
    for claim in claims:
        key = (claim.name, claim.basis)
        if key in seen:
            raise ClaimError(
                f"{component!r} has more than one {claim.basis} claim {claim.name!r}"
            )
        seen.add(key)


def manifest_to_dict(manifest: Manifest) -> dict[str, Any]:
    components: dict[str, Any] = {}
    for component, claims in sorted(manifest.items()):
        _check_unique(component, claims)
        if claims:
            ordered = sorted(claims, key=lambda c: (c.name, c.basis))
            components[component] = [claim.to_dict() for claim in ordered]
    return {"format_version": MANIFEST_FORMAT_VERSION, "components": components}


def load_manifest(path: Path | None = None) -> dict[str, tuple[Claim, ...]]:
    """Read a manifest. Raises :class:`ClaimError` that names a malformed entry."""
    target = path or default_manifest_path()
    try:
        content = target.read_bytes()
    except OSError as exc:
        raise ClaimError(f"Cannot read claims manifest {target}: {exc}") from exc
    return parse_manifest(content, target)


def parse_manifest(content: bytes, source: Path) -> dict[str, tuple[Claim, ...]]:
    """Read a manifest from bytes. ``source`` is named in errors."""
    try:
        data = json.loads(content.decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ClaimError(f"Cannot read claims manifest {source}: {exc}") from exc
    if not isinstance(data, dict) or set(data) != {"format_version", "components"}:
        raise ClaimError(
            "Malformed claims manifest: expected only 'format_version' and 'components'"
        )
    if data["format_version"] != MANIFEST_FORMAT_VERSION:
        raise ClaimError(
            f"Unsupported claims manifest format {data['format_version']!r}; "
            f"expected {MANIFEST_FORMAT_VERSION}"
        )
    if not isinstance(data["components"], dict):
        raise ClaimError("Malformed claims manifest: 'components' must be a mapping")
    manifest: dict[str, tuple[Claim, ...]] = {}
    for component, raw_claims in data["components"].items():
        if not isinstance(raw_claims, list):
            raise ClaimError(
                f"Malformed claims manifest: {component!r} must hold a list of claims"
            )
        claims: list[Claim] = []
        for i, raw in enumerate(raw_claims):
            try:
                claims.append(_parse_claim(raw))
            except ClaimError as exc:
                raise ClaimError(
                    f"Malformed claims manifest: {component!r}, claim {i}: {exc}"
                ) from exc
        _check_unique(component, claims)
        manifest[component] = tuple(claims)
    return manifest


def write_manifest(manifest: Manifest, path: Path | None = None) -> Path:
    """Write a manifest, replacing the old file only once the new one is complete.

    A signature covers the old bytes, so it is removed if they change. The manifest is
    then unsigned, rather than appearing to have been tampered with.
    """
    target = path or default_manifest_path()
    text = json.dumps(
        manifest_to_dict(manifest),
        indent=2,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )
    content = (text + "\n").encode("utf-8")
    if target.is_file() and target.read_bytes() == content:
        return target
    handle, temporary = tempfile.mkstemp(dir=target.parent, prefix=".manifest-")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(content)
        os.chmod(temporary, 0o644)
        signature_path(target).unlink(missing_ok=True)
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return target


# --- Digests and versions ---------------------------------------------------


def spec_digest(spec: Spec) -> str:
    """SHA-256 of what a spec declares. Property code is not covered, only names."""
    outputs = spec.outputs if isinstance(spec.outputs, str) else dict(spec.outputs)
    declared = {
        "inputs": dict(spec.inputs),
        "outputs": outputs,
        "effect": spec.effect,
        "arg_modes": sorted(spec.arg_modes),
        "extra": spec.extra,
        "version": spec.version,
        "properties": sorted(prop.name for prop in spec.properties),
    }
    return hashlib.sha256(canonical_json(declared)).hexdigest()


@lru_cache(maxsize=1)
def _distributions() -> Mapping[str, list[str]]:
    return importlib.metadata.packages_distributions()


def package_versions(module: str) -> dict[str, str]:
    """Versions of Python, vongole and the packages that ``module`` imports."""
    versions = {"python": platform.python_version()}
    own = {"vongole", module.partition(".")[0]}
    tops = {item.imported.partition(".")[0] for item in external_imports(module)}
    for top in sorted(tops | own):
        distributions = _distributions().get(top)
        if not distributions:
            versions[top] = _NOT_INSTALLED
            continue
        for name in sorted(set(distributions)):
            versions[name] = importlib.metadata.version(name)
    return versions


def missing_packages(versions: Mapping[str, str]) -> set[str]:
    """Packages that :func:`package_versions` did not find."""
    return {name for name, version in versions.items() if version == _NOT_INSTALLED}


# --- Making and checking claims ---------------------------------------------


def _component(name: str) -> ComponentEntry:
    try:
        return get_registry()[name]
    except KeyError:
        raise ClaimError(f"{name!r} is not an admitted component") from None


def import_flag(claim: Claim, entry: ComponentEntry) -> str | None:
    """Why the import check does not accept ``claim``, or None if it does."""
    if claim.name != NO_GENERATIVE_AI:
        return None
    if claim.basis == "reviewed" and claim.note.strip():
        return None
    flags = llm_client_imports(entry.primary().callable.__module__)
    if not flags:
        return None
    where = "; ".join(f"{f.module} line {f.line} imports {f.imported}" for f in flags)
    return (
        f"{where}. A {NO_GENERATIVE_AI} claim here must be reviewed, with a note "
        "that explains why the import does not matter"
    )


def make_claim(
    component: str,
    name: str,
    *,
    basis: str,
    author: str,
    note: str = "",
    reviewer: str | None = None,
    check: Mapping[str, Any] | None = None,
) -> Claim:
    """Make a claim about the code installed now. This does not record it."""
    entry = _component(component)
    primary = entry.primary()
    implementation = primary.callable
    try:
        claim = Claim(
            name=name,
            basis=basis,
            author=author,
            date=datetime.now(UTC).date().isoformat(),
            implementation_sha256=implementation_digest(
                implementation, primary.data_files
            ),
            spec_sha256=spec_digest(entry.spec),
            note=note,
            reviewer=reviewer,
            check=check,
            packages=package_versions(implementation.__module__),
        )
    except (ClaimError, AdmissionError) as exc:
        raise ClaimError(f"Cannot make a claim about {component!r}: {exc}") from exc
    if reason := import_flag(claim, entry):
        raise ClaimError(f"Cannot make a claim about {component!r}: {reason}")
    return claim


def with_claim(manifest: Manifest, component: str, claim: Claim) -> Manifest:
    """``manifest`` with ``claim`` added, replacing one of the same name and basis."""
    kept = [
        c
        for c in manifest.get(component, ())
        if (c.name, c.basis) != (claim.name, claim.basis)
    ]
    return {**manifest, component: (*kept, claim)}


def claim_status(component: str, claim: Claim) -> ClaimStatus:
    """Compare a stored claim with the installed code."""
    entry = get_registry().get(component)
    if entry is None:
        return ClaimStatus(component, claim, "stale", "component is not admitted")
    try:
        primary = entry.primary()
        live = implementation_digest(primary.callable, primary.data_files)
    except AdmissionError as exc:
        return ClaimStatus(component, claim, "stale", str(exc))
    changed = []
    if claim.implementation_sha256 != live:
        changed.append("code")
    if claim.spec_sha256 != spec_digest(entry.spec):
        changed.append("spec")
    if changed:
        reason = f"{' and '.join(changed)} changed since the claim was made"
        return ClaimStatus(component, claim, "stale", reason)
    if reason := import_flag(claim, entry):
        return ClaimStatus(component, claim, "refused", reason)
    return ClaimStatus(component, claim, "current")


def manifest_status(manifest: Manifest) -> list[ClaimStatus]:
    """Status of every claim, in component order."""
    return [
        claim_status(component, claim)
        for component, claims in sorted(manifest.items())
        for claim in sorted(claims, key=lambda c: (c.name, c.basis))
    ]


def current_claims(component: str, manifest: Manifest) -> tuple[Claim, ...]:
    """Claims that apply to ``component`` now. Anything else is unknown."""
    return tuple(
        claim
        for claim in manifest.get(component, ())
        if claim_status(component, claim).state == "current"
    )


def reaffirm(
    manifest: Manifest,
    components: Iterable[str],
    *,
    author: str,
    reviewer: str | None = None,
) -> tuple[Manifest, list[tuple[str, Claim]]]:
    """Renew the stale claims of the named components.

    A renewal is a new claim by ``author``, dated today. A ``reviewed`` claim needs
    ``reviewer``, or it becomes ``declared``. A ``tested`` claim is renewed only if
    its check passes again. Nothing is returned unless every renewal succeeds.
    """
    names = list(dict.fromkeys(components))
    if not names:
        raise ClaimError("Name the components whose claims you are renewing")
    stale_claims: dict[str, list[Claim]] = {}
    for component in names:
        _component(component)
        stale_claims[component] = [
            claim
            for claim in manifest.get(component, ())
            if claim_status(component, claim).state == "stale"
        ]
        if not stale_claims[component]:
            raise ClaimError(f"{component!r} has no stale claims to renew")
    retested = _retest(stale_claims, author=author)

    renewed: list[tuple[str, Claim]] = []
    out: Manifest = dict(manifest)
    for component, stale in stale_claims.items():
        # Old claims go first, so that a downgraded one is not left behind.
        out = {**out, component: tuple(c for c in out[component] if c not in stale)}
        for claim in stale:
            if claim.basis == "tested":
                new = retested[component]
            else:
                new = _renew(component, claim, author=author, reviewer=reviewer)
            if any((c.name, c.basis) == (new.name, new.basis) for c in out[component]):
                raise ClaimError(
                    f"{component!r} already has a {new.basis} claim {new.name!r}; "
                    "name a reviewer to renew the reviewed one"
                )
            out = with_claim(out, component, new)
            renewed.append((component, new))
    return out, renewed


def _retest(
    stale_claims: Mapping[str, Iterable[Claim]], *, author: str
) -> dict[str, Claim]:
    """Rerun the determinism check, once for all components that need it."""
    from vongole.claims import determinism

    # A package may be missing now only if it was missing for the old claim too.
    allowed: dict[str, set[str]] = {}
    for component, stale in stale_claims.items():
        for claim in stale:
            if claim.basis != "tested":
                continue
            check_id = (claim.check or {}).get("id")
            if claim.name != DETERMINISTIC or check_id != determinism.CHECK_ID:
                raise ClaimError(
                    f"{component!r}: cannot rerun the check behind {claim.name!r}; "
                    "record a new claim instead"
                )
            allowed[component] = missing_packages(claim.packages)
    if not allowed:
        return {}
    return {
        result.component: determinism.claim_from_result(
            result, author=author, allow_missing=allowed[result.component]
        )
        for result in determinism.check_seeds(allowed)
    }


def _renew(component: str, claim: Claim, *, author: str, reviewer: str | None) -> Claim:
    basis = claim.basis
    if basis == "reviewed" and reviewer is None:
        basis = "declared"
    return make_claim(
        component,
        claim.name,
        basis=basis,
        author=author,
        note=claim.note,
        reviewer=reviewer if basis == "reviewed" else None,
    )
