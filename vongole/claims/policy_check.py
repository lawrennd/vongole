"""Check components against an operator's policy (CIP-000F).

Anything not known to conform fails: a missing claim, a stale one, a candidate, or a
name that vongole does not know.

Nothing here runs when a pipeline does. A policy stops something only where a caller
uses :func:`require_components`, or acts on the results.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Iterable, Sequence

from vongole.candidates import get_candidates
from vongole.claims import (
    Claim,
    ClaimError,
    Manifest,
    claim_status,
    load_manifest,
    package_versions,
)
from vongole.claims.policy import Policy, Requirement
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

    The claims are unsigned, so their authors' names are only text.
    """

    component: str
    relied_on: tuple[Claim, ...] = ()
    failures: tuple[Failure, ...] = ()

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
    # vongole's own code is covered by the digest, so its version is left out.
    # Otherwise every release would fail claims about code that has not changed.
    module = get_registry()[component].primary().callable.__module__
    then = {k: v for k, v in claim.packages.items() if k != "vongole"}
    now = {k: v for k, v in package_versions(module).items() if k != "vongole"}
    return [
        f"{name} {then.get(name, 'not recorded')} then, {now.get(name, 'not used')} now"
        for name in sorted(set(then) | set(now))
        if then.get(name) != now.get(name)
    ]


def _problems(
    component: str, claim: Claim, requirement: Requirement, today: date
) -> list[Failure]:
    """Why ``claim`` does not satisfy ``requirement``. Empty if it does."""

    def fail(kind: str, message: str) -> Failure:
        text = f"{claim.basis} {claim.name!r} claim by {claim.author} {message}"
        return Failure(kind, text, claim.name)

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
    component: str, policy: Policy, manifests: Sequence[Manifest], today: date
) -> ComponentResult:
    # Candidates come first: an admitted component of the same name must not hide one.
    if component in get_candidates():
        message = "it is a candidate, and only admitted components can meet a policy"
        return ComponentResult(component, failures=(Failure("candidate", message),))
    if component not in get_registry():
        if component in access_namespace():
            message = (
                "it belongs to lynguine, and vongole holds no claims about lynguine's "
                "own functions"
            )
            return ComponentResult(component, failures=(Failure("lynguine", message),))
        message = "vongole has no component with this name. Check the spelling"
        return ComponentResult(component, failures=(Failure("unknown", message),))

    claims = [claim for manifest in manifests for claim in manifest.get(component, ())]
    relied_on: list[Claim] = []
    failures: list[Failure] = []
    for requirement in policy.require:
        matching = [claim for claim in claims if claim.name == requirement.claim]
        if not matching:
            message = (
                f"no {requirement.claim!r} claim. If the property holds, someone who "
                "knows the code can claim it"
            )
            failures.append(Failure("no-claim", message, requirement.claim))
            continue
        problems: list[Failure] = []
        for claim in matching:
            found = _problems(component, claim, requirement, today)
            if not found:
                relied_on.append(claim)
                break
            problems.extend(found)
        else:
            failures.extend(problems)
    return ComponentResult(component, tuple(relied_on), tuple(failures))


def check_components(
    names: Iterable[str],
    policy: Policy,
    manifests: Sequence[Manifest] | None = None,
) -> list[ComponentResult]:
    """Check each name against ``policy``. Results are in the order given.

    ``manifests`` defaults to vongole's own. With several, a requirement is met by a
    suitable claim in any of them. Components must already be loaded: one that is not
    fails as unknown.
    """
    if isinstance(names, str):
        raise ClaimError("names must be a list of component names, not one string")
    names = list(names)
    if not names:
        raise ClaimError("no component names to check")
    if manifests is None:
        manifests = [load_manifest()]
    today = datetime.now(timezone.utc).date()
    return [_check_component(name, policy, manifests, today) for name in names]


def require_components(
    names: Iterable[str],
    policy: Policy,
    manifests: Sequence[Manifest] | None = None,
) -> list[ComponentResult]:
    """As :func:`check_components`, but under ``enforce`` any failure raises.

    The :class:`PolicyRefusal` lists every failure. Under ``report`` the results are
    returned whether or not they pass.
    """
    results = check_components(names, policy, manifests)
    if policy.mode == "enforce" and not all(result.passed for result in results):
        raise PolicyRefusal(policy, results)
    return results
