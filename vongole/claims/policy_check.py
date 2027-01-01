"""Check components against an operator's policy (CIP-000F).

Anything not known to conform fails: a missing claim, a stale one, a candidate, or a
name that vongole does not know.

Nothing here runs when a pipeline does. A policy stops something only where a caller
uses :func:`require_components`, or acts on the results.

If the policy names trusted signers, a claim counts only when its manifest is signed by
one of them. If signatures cannot be checked at all, the whole check raises.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Iterable, Mapping, Sequence

from vongole.candidates import get_candidates
from vongole.claims import (
    Claim,
    ClaimError,
    Manifest,
    claim_status,
    package_versions,
)
from vongole.claims.policy import Policy, Requirement
from vongole.claims.signing import (
    ManifestFile,
    SignatureResult,
    check_signature,
    read_manifest_file,
)
from vongole.registry import access_namespace, get_registry


@dataclass(frozen=True)
class Failure:
    """One reason why a component does not meet a policy.

    ``claim`` is the required claim, or None when the component itself is the problem.
    """

    kind: str
    message: str
    claim: str | None = None


@dataclass(frozen=True)
class ComponentResult:
    """Whether one component meets a policy, and the claims that show it.

    ``signed_by`` maps each claim relied on to the trusted signers of its manifest. It is
    empty if the policy names no signers: then nothing confirms who made the claims.
    """

    component: str
    relied_on: tuple[Claim, ...] = ()
    failures: tuple[Failure, ...] = ()
    signed_by: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return not self.failures


class PolicyRefusal(ValueError):
    """Raised by :func:`require_components` under ``enforce``."""

    def __init__(self, policy: Policy, results: Sequence[ComponentResult]) -> None:
        self.policy = policy
        self.results = tuple(results)
        lines = [
            f"{result.component!r} does not meet policy {policy.name!r}: "
            f"{failure.message}"
            for result in results
            for failure in result.failures
        ]
        super().__init__("\n".join(lines))


def _same_person(first: str, second: str | None) -> bool:
    def plain(name: str) -> str:
        return " ".join(name.split()).casefold()

    return second is not None and plain(first) == plain(second)


def _package_changes(component: str, claim: Claim) -> list[str]:
    # The digest covers code in vongole and in the function's own package, so their
    # versions are left out. Otherwise every release would fail claims about code that
    # has not changed.
    module = get_registry()[component].primary().callable.__module__
    own = {"vongole", module.partition(".")[0]}
    then = {k: v for k, v in claim.packages.items() if k not in own}
    now = {k: v for k, v in package_versions(module).items() if k not in own}
    return [
        f"{name} {then.get(name, 'not recorded')} then, {now.get(name, 'not used')} now"
        for name in sorted(set(then) | set(now))
        if then.get(name) != now.get(name)
    ]


@dataclass(frozen=True)
class _Source:
    """A manifest's claims, and its signature if the policy asks for one."""

    claims: Manifest
    signature: SignatureResult | None = None


def _source(manifest: Manifest | ManifestFile, policy: Policy) -> _Source:
    claims = manifest.claims if isinstance(manifest, ManifestFile) else manifest
    if policy.allowed_signers is None:
        return _Source(claims)
    if isinstance(manifest, ManifestFile):
        data, signature = manifest.data, manifest.signature
    else:
        data, signature = b"", None
    return _Source(claims, check_signature(data, signature, policy.allowed_signers))


def _trusted_signers(
    signature: SignatureResult, requirement: Requirement
) -> tuple[str, ...]:
    return tuple(name for name in signature.signers if name in requirement.signers)


def _problems(
    component: str,
    claim: Claim,
    requirement: Requirement,
    signature: SignatureResult | None,
    today: date,
) -> list[Failure]:
    """Why ``claim`` does not satisfy ``requirement``. Empty if it does."""

    def fail(kind: str, message: str) -> Failure:
        text = f"{claim.basis} {claim.name!r} claim by {claim.author} {message}"
        return Failure(kind, text, claim.name)

    if signature is not None:
        if signature.state != "trusted":
            return [
                fail(
                    signature.state,
                    f"does not count. Its manifest: {signature.message}",
                )
            ]
        if not _trusted_signers(signature, requirement):
            return [
                fail(
                    "signer",
                    f"is signed by {' and '.join(signature.signers)}, whom the policy "
                    "does not trust for this claim",
                )
            ]

    status = claim_status(component, claim)
    if status.state == "stale":
        reviewer = " --reviewer PERSON" if claim.basis == "reviewed" else ""
        return [
            fail(
                "stale",
                f"is stale: {status.reason}. Read the change, then run "
                f"'vongole claims reaffirm {component} --by PERSON{reviewer}'",
            )
        ]
    if status.state != "current":
        return [fail("refused", f"is refused: {status.reason}")]
    if claim.basis not in requirement.basis:
        accepted = " or ".join(requirement.basis)
        return [fail("basis", f"is not enough: the policy needs it to be {accepted}")]

    failures = []
    if (
        requirement.independent_review
        and claim.basis == "reviewed"
        and _same_person(claim.author, claim.reviewer)
    ):
        failures.append(
            fail(
                "not-independent",
                "was reviewed by its author: the policy needs a different reviewer",
            )
        )
    if requirement.max_age_days is not None:
        age = (today - date.fromisoformat(claim.date)).days
        if age < 0:
            failures.append(
                fail("future", f"is dated {claim.date}, in the future. Correct it")
            )
        elif age > requirement.max_age_days:
            failures.append(
                fail(
                    "too-old",
                    f"is {age} days old: the policy allows {requirement.max_age_days}. "
                    "Check the component again and make a new claim",
                )
            )
    if requirement.match_packages:
        if changes := _package_changes(component, claim):
            failures.append(
                fail(
                    "packages",
                    f"was made with other package versions ({'; '.join(changes)}). "
                    "Install those, or check the component again and make a new claim",
                )
            )
    return failures


def _check_component(
    component: str, policy: Policy, sources: Sequence[_Source], today: date
) -> ComponentResult:
    # Candidates come first: an admitted component of the same name must not hide one.
    if component in get_candidates():
        message = "it is a candidate, and only admitted components can meet a policy"
        return ComponentResult(component, failures=(Failure("candidate", message),))
    if component not in get_registry():
        if component in access_namespace():
            message = (
                "it belongs to lynguine, and has not been registered with vongole, so "
                "nothing is known about it"
            )
            return ComponentResult(component, failures=(Failure("lynguine", message),))
        message = "vongole has no component with this name. Check the spelling"
        return ComponentResult(component, failures=(Failure("unknown", message),))
    entry = get_registry()[component]
    if entry.access and entry.highest_evidence_level() in (None, "L0"):
        problem = entry.primary().evidence_problem or "none was recorded"
        message = f"it has no current L1 evidence: {problem}"
        return ComponentResult(component, failures=(Failure("evidence", message),))

    claims = [
        (claim, source.signature)
        for source in sources
        for claim in source.claims.get(component, ())
    ]
    signed_by: dict[str, tuple[str, ...]] = {}
    relied_on: list[Claim] = []
    failures: list[Failure] = []
    for requirement in policy.require:
        matching = [pair for pair in claims if pair[0].name == requirement.claim]
        if not matching:
            message = (
                f"no {requirement.claim!r} claim. If the property holds, someone who "
                "knows the code can claim it"
            )
            failures.append(Failure("no-claim", message, requirement.claim))
            continue
        problems: list[Failure] = []
        for claim, signature in matching:
            found = _problems(component, claim, requirement, signature, today)
            if not found:
                relied_on.append(claim)
                if signature is not None:
                    signed_by[claim.name] = _trusted_signers(signature, requirement)
                break
            problems.extend(found)
        else:
            failures.extend(problems)
    return ComponentResult(component, tuple(relied_on), tuple(failures), signed_by)


def check_components(
    names: Iterable[str],
    policy: Policy,
    manifests: Sequence[Manifest | ManifestFile] | None = None,
) -> list[ComponentResult]:
    """Check each name against ``policy``. Results are in the order given.

    ``manifests`` defaults to vongole's own. With several, a requirement is met by a
    suitable claim in any of them. A manifest given as a plain mapping has no signature.
    Components must already be loaded: one that is not fails as unknown.
    """
    if isinstance(names, str):
        raise ClaimError("names must be a list of component names, not one string")
    names = list(names)
    if not names:
        raise ClaimError("no component names to check")
    if manifests is None:
        manifests = [read_manifest_file()]
    sources = [_source(manifest, policy) for manifest in manifests]
    today = datetime.now(timezone.utc).date()
    return [_check_component(name, policy, sources, today) for name in names]


def require_components(
    names: Iterable[str],
    policy: Policy,
    manifests: Sequence[Manifest | ManifestFile] | None = None,
) -> list[ComponentResult]:
    """As :func:`check_components`, but under ``enforce`` any failure raises.

    The :class:`PolicyRefusal` lists every failure. Under ``report`` the results are
    returned whether or not they pass.
    """
    results = check_components(names, policy, manifests)
    if policy.mode == "enforce" and not all(result.passed for result in results):
        raise PolicyRefusal(policy, results)
    return results
