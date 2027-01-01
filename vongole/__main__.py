"""CLI entry point: ``candidates`` (CIP-000A), ``claims`` and ``policy`` (CIP-000F)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from vongole.candidates import format_candidates_report, load_candidate_paths
from vongole.registry import AdmissionError


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vongole",
        description="Verified assessment compute registry tools.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    cand = sub.add_parser(
        "candidates",
        help="Inspect staged candidate compute functions (CIP-000A).",
    )
    cand_sub = cand.add_subparsers(dest="candidates_command", required=True)

    report = cand_sub.add_parser(
        "report",
        help="List loaded candidates, their Specs, and promotion requirements.",
    )
    report.add_argument(
        "--root",
        default=".",
        help="Project root confining candidate paths (default: current directory).",
    )
    report.add_argument(
        "--candidate-path",
        action="append",
        dest="candidate_paths",
        default=None,
        help="Directory or .py file under --root to load candidates from (repeatable; defaults to '_compute' if present).",
    )
    _add_claims_parser(sub)
    _add_policy_parser(sub)
    return parser


def _add_claims_parser(sub: Any) -> None:
    claims = sub.add_parser(
        "claims", help="Inspect and renew claims about components (CIP-000F)."
    )
    claims_sub = claims.add_subparsers(dest="claims_command", required=True)

    report = claims_sub.add_parser(
        "report", help="List each component's claims, and those that are stale."
    )

    renew = claims_sub.add_parser(
        "reaffirm",
        help="Renew the stale claims of the named components.",
        description=(
            "Renew the stale claims of the named components, as new claims dated "
            "today. Read the changed code first: you are vouching for it."
        ),
    )
    renew.add_argument("names", nargs="+", metavar="NAME")
    renew.add_argument("--by", required=True, help="Who is making the claims.")
    renew.add_argument(
        "--reviewer",
        help="Who reviewed the changed code. Without it, reviewed claims become "
        "declared.",
    )

    check = claims_sub.add_parser(
        "check-determinism",
        help="Run components repeatedly and compare the outputs.",
    )
    check.add_argument("names", nargs="*", metavar="NAME", help="Default: all.")
    check.add_argument("--runs", type=int, default=3)
    check.add_argument(
        "--record-by",
        metavar="PERSON",
        help="Record a tested claim, made by PERSON, for each component that passes.",
    )
    check.add_argument(
        "--allow-missing",
        action="append",
        default=[],
        metavar="PACKAGE",
        help="Record a pass even though PACKAGE, which the code imports, is not "
        "installed (repeatable). Only for components that do not use it.",
    )

    sign = claims_sub.add_parser(
        "sign",
        help="Sign a manifest with an SSH key.",
        description=(
            "Sign a manifest with an SSH key. You are vouching for every claim in it, so "
            "read them first with 'vongole claims report'. ssh-keygen asks for the "
            "passphrase if there is one: vongole never sees it."
        ),
    )
    sign.add_argument(
        "--key",
        type=Path,
        required=True,
        help="Private key file, or the public key of one held in ssh-agent.",
    )

    verify = claims_sub.add_parser(
        "verify",
        help="Check who signed a manifest.",
        epilog="Exit status: 0 if trusted, 1 if not, 2 if it could not be checked.",
    )
    verify.add_argument("--allowed-signers", type=Path, required=True, metavar="FILE")
    verify.add_argument(
        "--signer",
        required=True,
        metavar="NAME",
        help="Who must have signed it, as named in FILE.",
    )

    for command in (report, renew, check, sign, verify):
        command.add_argument(
            "--manifest", type=Path, help="Manifest file (default: vongole's own)."
        )


def _add_policy_parser(sub: Any) -> None:
    policy = sub.add_parser(
        "policy", help="Check components against an operator's policy (CIP-000F)."
    )
    policy_sub = policy.add_subparsers(dest="policy_command", required=True)
    check = policy_sub.add_parser(
        "check",
        help="Say which components meet a policy, and why the others do not.",
        description=(
            "Say which components meet a policy, and why the others do not. This does "
            "not stop a pipeline from running."
        ),
        epilog=(
            "Exit status: 0 if all pass, or in report mode; 1 if any fail in enforce "
            "mode; 2 if the check could not be made."
        ),
    )
    check.add_argument("names", nargs="*", metavar="NAME")
    check.add_argument("--policy", type=Path, required=True, help="Policy file (TOML).")
    check.add_argument(
        "--all", action="store_true", help="Check every admitted component."
    )
    check.add_argument(
        "--manifest",
        action="append",
        dest="manifests",
        metavar="FILE",
        help="Manifest file (repeatable). The default is vongole's own. If you name "
        "any, add '--manifest vongole' to use vongole's own as well.",
    )
    check.add_argument("--json", action="store_true", help="Print JSON.")


def _claims_report(manifest: Any) -> None:
    from vongole.claims import manifest_status
    from vongole.registry import get_registry

    statuses = manifest_status(manifest)
    for name in sorted(set(get_registry()) | set(manifest)):
        mine = [status for status in statuses if status.component == name]
        print(name if mine else f"{name}: no claims")
        for status in mine:
            claim = status.claim
            who = f"by {claim.author}"
            if claim.reviewer:
                who += f", reviewed by {claim.reviewer}"
            line = f"  {claim.name} ({claim.basis}) {who}, {claim.date}"
            if status.state != "current":
                line += f" - {status.state.upper()}: {status.reason}"
            print(line)
    counts = {
        state: sum(status.state == state for status in statuses)
        for state in ("current", "stale", "refused")
    }
    print(", ".join(f"{count} {state}" for state, count in counts.items()))


def _write_claims(manifest: Any, path: Path | None) -> None:
    from vongole.claims import signature_path, write_manifest

    was_signed = signature_path(path).exists()
    write_manifest(manifest, path)
    if was_signed and not signature_path(path).exists():
        print("The signature was removed, because the claims have changed. Sign again.")


def _verify_claims(args: argparse.Namespace) -> int:
    from vongole.claims import ClaimError
    from vongole.claims.signing import (
        check_signature,
        load_allowed_signers,
        read_manifest_file,
    )

    allowed = load_allowed_signers(args.allowed_signers)
    if args.signer not in allowed.identities:
        raise ClaimError(f"{args.signer!r} is not listed in {args.allowed_signers}")
    manifest = read_manifest_file(args.manifest)
    result = check_signature(manifest.data, manifest.signature, allowed)
    trusted = args.signer in result.signers
    print(f"{manifest.path}: {result.message}")
    if result.signers and not trusted:
        print(f"It was not signed by {args.signer}.")
    return int(not trusted)


def _sign_claims(args: argparse.Namespace) -> int:
    from collections import Counter

    from vongole.claims import ClaimError, manifest_status, signature_path
    from vongole.claims.signing import read_manifest_file, sign_manifest

    manifest = read_manifest_file(args.manifest)
    counts = Counter(status.state for status in manifest_status(manifest.claims))
    print(
        f"{sum(counts.values())} claims: {counts['current']} current, "
        f"{counts['stale']} stale, {counts['refused']} refused",
        flush=True,
    )
    if not counts:
        raise ClaimError("there are no claims to sign")
    if counts["stale"] or counts["refused"]:
        raise ClaimError("not signed: renew or remove the claims that are not current")
    fingerprint = sign_manifest(args.key, manifest)
    print(f"Signed with key {fingerprint}: {signature_path(args.manifest)}")
    return 0


def _run_claims(args: argparse.Namespace) -> int:
    from vongole import claims
    from vongole.seeds import load_seeds

    if args.claims_command == "verify":
        return _verify_claims(args)
    load_seeds()
    if args.claims_command == "sign":
        return _sign_claims(args)
    manifest: Any = claims.load_manifest(args.manifest)
    if args.claims_command == "report":
        _claims_report(manifest)
        return 0
    if args.claims_command == "reaffirm":
        manifest, renewed = claims.reaffirm(
            manifest, args.names, author=args.by, reviewer=args.reviewer
        )
        _write_claims(manifest, args.manifest)
        for name, claim in renewed:
            print(f"{name}: renewed {claim.name} ({claim.basis})")
        return 0

    from vongole.claims import determinism

    results = determinism.check_seeds(args.names, runs=args.runs)
    for result in results:
        detail = f" ({result.detail})" if result.detail else ""
        if result.outcome == "passed" and (
            missing := determinism.missing_for(result.component)
        ):
            detail = f" (without {', '.join(sorted(missing))})"
        print(f"{result.component}: {result.outcome}{detail}")
    if args.record_by:
        allowed = set(args.allow_missing)
        passed = [
            result
            for result in results
            if result.outcome == "passed"
            and determinism.missing_for(result.component) <= allowed
        ]
        for result in passed:
            claim = determinism.claim_from_result(
                result, author=args.record_by, allow_missing=allowed
            )
            manifest = claims.with_claim(manifest, result.component, claim)
        _write_claims(manifest, args.manifest)
        print(f"Recorded {len(passed)} claims")
    return int(any(result.outcome in {"differed", "failed"} for result in results))


def _run_policy_check(args: argparse.Namespace) -> int:
    from vongole.claims import ClaimError
    from vongole.claims.policy import load_policy
    from vongole.claims.policy_check import check_components
    from vongole.claims.signing import read_manifest_file
    from vongole.registry import get_registry
    from vongole.seeds import load_seeds

    if args.all and args.names:
        raise ClaimError("give component names or --all, not both")
    policy = load_policy(args.policy)
    sources = args.manifests or ["vongole"]
    manifests = [
        read_manifest_file(None if source == "vongole" else Path(source))
        for source in sources
    ]
    load_seeds()
    names = sorted(get_registry()) if args.all else args.names
    results = check_components(names, policy, manifests)
    failed = sum(not result.passed for result in results)
    signed = policy.allowed_signers is not None

    if args.json:
        output = {
            "policy": {
                "name": policy.name,
                "version": policy.version,
                "mode": policy.mode,
                "sha256": policy.digest(),
            },
            "manifests": sources,
            "claims_signed": signed,
            "passed": failed == 0,
            "components": [
                {
                    "name": result.component,
                    "passed": result.passed,
                    "claims": [claim.to_dict() for claim in result.relied_on],
                    "signed_by": {k: list(v) for k, v in result.signed_by.items()},
                    "failures": [
                        {"kind": f.kind, "claim": f.claim, "message": f.message}
                        for f in result.failures
                    ],
                }
                for result in results
            ],
        }
        print(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        for result in results:
            if result.passed:
                relied_on = ", ".join(
                    f"{claim.name} {claim.basis} by {claim.author}"
                    + (
                        f", signed by {' and '.join(result.signed_by[claim.name])}"
                        if signed
                        else ""
                    )
                    for claim in result.relied_on
                )
                print(f"{result.component}: passes ({relied_on})")
            else:
                reasons = "; ".join(failure.message for failure in result.failures)
                print(f"{result.component}: FAILS - {reasons}")
        print(
            f"{len(results) - failed} pass, {failed} fail: policy {policy.name!r} "
            f"version {policy.version!r}, {policy.mode} mode"
        )
        if signed:
            print("Only claims signed by someone the policy trusts were counted.")
        else:
            print(
                "Signatures were not checked, so nothing confirms who made the claims."
            )
    return int(failed > 0 and policy.mode == "enforce")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "candidates" and args.candidates_command == "report":
        root = Path(args.root).resolve()
        paths = args.candidate_paths
        if paths is None:
            default_dir = root / "_compute"
            paths = ["_compute"] if default_dir.is_dir() else []
        entries = load_candidate_paths(paths, project_root=root)
        print(format_candidates_report(entries))
        return 0

    if args.command == "claims":
        from vongole.claims import ClaimError

        try:
            return _run_claims(args)
        except (AdmissionError, ClaimError) as exc:
            print(f"vongole claims: {exc}", file=sys.stderr)
            return 2 if args.claims_command == "verify" else 1

    if args.command == "policy":
        from vongole.claims import ClaimError

        try:
            return _run_policy_check(args)
        except (AdmissionError, ClaimError) as exc:
            print(f"vongole policy: {exc}", file=sys.stderr)
            return 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
