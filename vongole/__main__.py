"""CLI entry point for vongole: ``candidates`` (CIP-000A), ``claims`` (CIP-000F)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Sequence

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

    for command in (report, renew, check):
        command.add_argument(
            "--manifest", type=Path, help="Manifest file (default: vongole's own)."
        )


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


def _run_claims(args: argparse.Namespace) -> int:
    from vongole import claims
    from vongole.seeds import load_seeds

    load_seeds()
    manifest: Any = claims.load_manifest(args.manifest)
    if args.claims_command == "report":
        _claims_report(manifest)
        return 0
    if args.claims_command == "reaffirm":
        manifest, renewed = claims.reaffirm(
            manifest, args.names, author=args.by, reviewer=args.reviewer
        )
        claims.write_manifest(manifest, args.manifest)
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
        claims.write_manifest(manifest, args.manifest)
        print(f"Recorded {len(passed)} claims")
    return int(any(result.outcome in {"differed", "failed"} for result in results))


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
            return 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
