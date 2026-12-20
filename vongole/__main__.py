"""CLI entry point for vongole (CIP-000A: ``vongole candidates report``)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from vongole.candidates import format_candidates_report, load_candidate_paths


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
    return parser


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

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
