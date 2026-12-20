---
id: "2026-12-20_cip000b-missing-default-wrapper"
title: "CIP-000B: Wrapper that drops missing typed scalar arguments"
status: "Completed"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["000B"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip000b-audit-nan-handling"
tags:
- backlog
- features
- vongole
- cip000b
- registry
---

# Task: Missing-value wrapper in `admitted_compute_entries`

> Implements steps 2 to 4 of CIP-000B (HOW).

## Description

In `vongole/registry.py`:

- Add a missing-value test: `None`, `""`, `float('nan')`, `numpy.nan` and `pandas.NA` are missing; lists, arrays, mappings and non-empty strings are not.
- Add `_omit_missing_defaults(spec, fn)`. For each `Spec.inputs` entry of a scalar type (`int`, `integer`, `float`, `number`, `bool`, `boolean`) whose parameter has a default, drop the keyword when its value is missing. Parameters without a default pass through unchanged. Build it once per entry with `functools.wraps`; skip entries with nothing to guard.
- Emit the wrapper from `admitted_compute_entries` (`"function": ...`). The registry keeps the raw callable.

Add `tests/test_cip000b_missing_args.py`.

## Acceptance Criteria

- [x] `None`, `""`, NaN and `pandas.NA` through an emitted entry give the default (for example `n: int = 64`)
- [x] `0`, `False`, `0.0` and real strings are not treated as missing
- [x] Required parameters, and empty lists, arrays and mappings, pass through unchanged
- [x] `inspect.signature` and `__wrapped__` of an emitted function match the registered callable; the registry still holds the raw one
- [x] `pytest tests/test_seeds.py` passes without regenerating `seeds.json`
- [x] End to end through `vongole.Compute` against released lynguine 0.1.2, with NaN in a stored `int` field: the default is used
- [x] Any behaviour change found by the audit is covered by a test

## Implementation Notes

Do not wrap at admission time: L0/L1 evidence must describe the function as written. Run tests in the project `.venv` and discard the `recorded` date churn in `seeds.json` before committing.

## Related

- CIP: 000B
- Used by: CIP-0009 (empty-store check)

## Progress Updates

### 2026-12-20

Task created from accepted CIP-000B.

### 2026-12-20 — implemented

Added `SCALAR_INPUT_TYPES`, `_is_missing_scalar`, and `_omit_missing_defaults` in `vongole/registry.py`, wired into `admitted_compute_entries`. Added `tests/test_cip000b_missing_args.py` (40 cases, exercised against both released `lynguine 0.1.2` and `lynguine` with CIP-001F coercion). Full suite passes (184 passed) without regenerating `seeds.json`.
