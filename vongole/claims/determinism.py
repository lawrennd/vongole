"""Repeated-run check behind ``tested`` claims of determinism (CIP-000F).

Each run is a new process with its own ``PYTHONHASHSEED`` and an empty working
directory. It calls every component on its examples and fingerprints the outputs.
Fingerprints must match exactly.

A pass means that no difference was found on these examples and this machine. It
does not prove that a component is deterministic.
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import hashlib
import importlib
import json
import os
import subprocess
import sys
import tempfile
import time as clock
from collections.abc import Callable, Iterable, Mapping, Sequence, Set
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from vongole.claims import (
    DETERMINISTIC,
    Claim,
    ClaimError,
    make_claim,
    missing_packages,
    package_versions,
)
from vongole.registry import get_registry
from vongole.seeds import load_seeds, seed_examples

CHECK_ID = "repeated-runs"
CHECK_VERSION = "1"
DEFAULT_RUNS = 3
RUN_TIMEOUT_SECONDS = 300
# Runs overlap to save time, but start apart so that clock values differ.
_MAX_PARALLEL = 3
_STAGGER_SECONDS = 1.1

# Outputs of these depend on things that are not inputs: a service, or files.
_UNTESTED_EFFECTS = {
    "external": "calls an outside service",
    "read-io": "depends on files that are not among its inputs",
}

# Name to (function, keyword arguments of each call).
Cases = Mapping[str, tuple[Callable[..., Any], Sequence[Mapping[str, Any]]]]

SEED_CASES = "vongole.claims.determinism:seed_cases"


@dataclasses.dataclass(frozen=True)
class Result:
    """``outcome`` is ``passed``, ``differed``, ``failed`` or ``skipped``."""

    component: str
    outcome: str
    detail: str = ""
    runs: int = 0
    examples: int = 0


# --- Fingerprints -----------------------------------------------------------


def _encode(value: Any) -> Any:
    """JSON-friendly form that keeps types, exact numbers and element order.

    Raises ``TypeError`` for types it does not know. Falling back to ``repr`` could
    hide a difference, or invent one from a memory address.
    """
    if value is None or isinstance(value, (bool, str)):
        return [type(value).__name__, value]
    if isinstance(value, np.generic) and not isinstance(value, np.void):
        return ["numpy", value.dtype.str, value.tobytes().hex()]
    if isinstance(value, int):
        return ["int", str(value)]
    if isinstance(value, float):
        return ["float", value.hex()]
    if isinstance(value, complex):
        return ["complex", value.real.hex(), value.imag.hex()]
    if isinstance(value, (bytes, bytearray)):
        return ["bytes", bytes(value).hex()]
    if isinstance(value, (date, datetime, time)):
        return [type(value).__name__, value.isoformat()]
    if isinstance(value, timedelta):
        return ["timedelta", value.days, value.seconds, value.microseconds]
    if isinstance(value, Path):
        return ["path", str(value)]
    if isinstance(value, np.ndarray):
        if value.dtype.hasobject:
            data: Any = [_encode(item) for item in value.ravel().tolist()]
        else:
            data = hashlib.sha256(value.tobytes()).hexdigest()
        return ["array", value.dtype.str, list(value.shape), data]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        items = [
            [f.name, _encode(getattr(value, f.name))] for f in dataclasses.fields(value)
        ]
        return ["dataclass", type(value).__qualname__, items]
    if isinstance(value, Mapping):
        # A list, not a JSON object, so that key order counts.
        return ["mapping", [[_encode(k), _encode(v)] for k, v in value.items()]]
    if isinstance(value, (list, tuple)):
        return [type(value).__name__, [_encode(item) for item in value]]
    if isinstance(value, Set):
        # A set has no order of its own, so its iteration order does not count.
        return ["set", sorted(json.dumps(_encode(item)) for item in value)]
    raise TypeError(f"cannot compare values of type {type(value).__qualname__}")


def fingerprint(value: Any) -> str:
    return hashlib.sha256(json.dumps(_encode(value)).encode("utf-8")).hexdigest()


# --- One run, in its own process --------------------------------------------


def skip_reason(name: str) -> str | None:
    """Why a seed cannot be tested, or None if it can."""
    entry = get_registry().get(name)
    if entry is None:
        raise ClaimError(f"{name!r} is not an admitted component")
    if entry.access:
        return "it belongs to lynguine, and is not one of vongole's seeds"
    if reason := _UNTESTED_EFFECTS.get(entry.spec.effect):
        return reason
    examples, extra = seed_examples(name)
    if any(callable(value) for value in extra.values()):
        return "its examples need a stand-in for another function"
    return None if examples else "it has no examples"


def seed_cases() -> Cases:
    """Every seed that can be tested, with its L1 examples."""
    load_seeds()
    cases: dict[str, tuple[Callable[..., Any], list[dict[str, Any]]]] = {}
    for name, entry in get_registry().items():
        if skip_reason(name) is None:
            examples, extra = seed_examples(name)
            calls = [{**example, **extra} for example in examples]
            cases[name] = (entry.primary().callable, calls)
    return cases


def _run_cases(cases: Cases, names: Iterable[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in names:
        function, calls = cases[name]
        prints: list[str] = []
        try:
            for call in calls:
                prints.append(fingerprint(function(**copy.deepcopy(dict(call)))))
        except Exception as exc:
            error = f"example {len(prints)}: {type(exc).__name__}: {exc}"
            out[name] = {"error": error}
        else:
            out[name] = {"fingerprints": prints}
    return out


def _worker(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("cases")
    parser.add_argument("output", type=Path)
    parser.add_argument("names", nargs="+")
    args = parser.parse_args(argv)
    module, _, attribute = args.cases.partition(":")
    cases = getattr(importlib.import_module(module), attribute)()
    # Written to a file, because components may print.
    results = _run_cases(cases, args.names)
    args.output.write_text(json.dumps(results), encoding="utf-8")
    return 0


# --- The check --------------------------------------------------------------


def _one_run(cases: str, names: Sequence[str], hash_seed: int) -> dict[str, Any]:
    package_parent = str(Path(__file__).resolve().parents[2])
    search = [package_parent, *filter(None, [os.environ.get("PYTHONPATH")])]
    environment = {
        **os.environ,
        "PYTHONHASHSEED": str(hash_seed),
        "PYTHONPATH": os.pathsep.join(search),
    }
    # The check needs stored evidence, and must not rewrite it.
    environment.pop("VONGOLE_REVERIFY_L1", None)
    with tempfile.TemporaryDirectory(prefix="vongole-determinism-") as temporary:
        work = Path(temporary, "work")
        work.mkdir()
        output = Path(temporary, "results.json")
        start = "from vongole.claims.determinism import _worker; _worker()"
        try:
            done = subprocess.run(
                [sys.executable, "-c", start, cases, str(output), *names],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                timeout=RUN_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as exc:
            raise ClaimError(
                f"A determinism run took over {RUN_TIMEOUT_SECONDS} seconds"
            ) from exc
        if done.returncode or not output.is_file():
            last = (done.stderr.strip().splitlines() or ["no error output"])[-1]
            raise ClaimError(f"A determinism run did not finish: {last}")
        return json.loads(output.read_text(encoding="utf-8"))


def _compare(name: str, runs: Sequence[Mapping[str, Any]]) -> Result:
    for i, run in enumerate(runs, start=1):
        if "error" in run[name]:
            return Result(name, "failed", f"run {i}, {run[name]['error']}")
    first = runs[0][name]["fingerprints"]
    for i, run in enumerate(runs[1:], start=2):
        for j, (a, b) in enumerate(zip(first, run[name]["fingerprints"], strict=True)):
            if a != b:
                return Result(name, "differed", f"example {j} differs in run {i}")
    return Result(name, "passed", runs=len(runs), examples=len(first))


def run_check(
    names: Sequence[str], *, runs: int = DEFAULT_RUNS, cases: str = SEED_CASES
) -> list[Result]:
    """Run ``names`` in ``runs`` processes and compare the outputs.

    ``cases`` is ``module:function``, where the function returns :data:`Cases`.
    """
    if runs < 2:
        raise ClaimError("The determinism check needs at least two runs")
    if not names:
        return []
    with ThreadPoolExecutor(max_workers=_MAX_PARALLEL) as pool:
        pending = []
        for hash_seed in range(1, runs + 1):
            if pending:
                clock.sleep(_STAGGER_SECONDS)
            pending.append(pool.submit(_one_run, cases, names, hash_seed))
        outputs = [run.result() for run in pending]
    return [_compare(name, outputs) for name in names]


def check_seeds(
    names: Iterable[str] | None = None, *, runs: int = DEFAULT_RUNS
) -> list[Result]:
    """Check the named seeds, or all of them, and say which were skipped."""
    load_seeds()
    wanted = list(dict.fromkeys(names)) if names else sorted(get_registry())
    skipped = {name: reason for name in wanted if (reason := skip_reason(name))}
    checked = run_check([n for n in wanted if n not in skipped], runs=runs)
    by_name = {result.component: result for result in checked}
    return [
        by_name.get(name) or Result(name, "skipped", skipped[name]) for name in wanted
    ]


def missing_for(component: str) -> set[str]:
    """Packages that the component's code imports and that are not installed.

    Without them a component may run simpler fallback code, or never reach the code
    that needs them, so a pass says less than it seems to.
    """
    module = get_registry()[component].primary().callable.__module__
    return missing_packages(package_versions(module))


def claim_from_result(
    result: Result, *, author: str, allow_missing: Set[str] = frozenset()
) -> Claim:
    """Turn a pass into a ``tested`` claim. Any other outcome is refused.

    So is a pass without a package that the code imports, unless it is named in
    ``allow_missing``. The note then says which packages were missing.
    """
    if result.outcome != "passed":
        raise ClaimError(
            f"{result.component!r} has no determinism result to record: "
            f"{result.outcome} ({result.detail})"
        )
    missing = missing_for(result.component)
    if refused := sorted(missing - allow_missing):
        raise ClaimError(
            f"{result.component!r} was tested without {', '.join(refused)}, which its "
            "code imports. Install it, or allow it if the component does not use it"
        )
    note = "No difference was found between runs. This does not prove determinism."
    if missing:
        note += f" Tested without {', '.join(sorted(missing))}."
    return make_claim(
        result.component,
        DETERMINISTIC,
        basis="tested",
        author=author,
        note=note,
        check={
            "id": CHECK_ID,
            "version": CHECK_VERSION,
            "runs": result.runs,
            "examples": result.examples,
        },
    )
