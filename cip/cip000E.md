---
author: "Neil D. Lawrence"
created: "2026-12-27"
id: "000E"
last_updated: "2026-12-27"
status: "Proposed"
compressed: false
related_requirements: []
related_cips: ["0005", "0007", "000D"]
tags:
- cip
- lint
- ruff
- typing
- mypy
title: "Lint and static type checks for vongole"
---

# CIP-000E: Lint and static type checks for vongole

> **Cross-repo note**: This is the pilot. lynguine CIP-0042 and referia CIP-0041
> are the matching plans, and reuse the tool choice and shared settings made here.

## Status

- [x] Proposed - Initial idea documented
- [ ] Accepted - Approved, ready to start work
- [ ] In Progress - Actively being implemented
- [ ] Implemented - Work complete, awaiting verification
- [ ] Closed - Verified and complete
- [ ] Rejected - Will not be implemented (add reason, use superseded_by if replaced)
- [ ] Deferred - Postponed (use blocked_by field to indicate blocker)

## Summary

Add Ruff and mypy to vongole and run both in CI. Ruff finds undefined names,
shadowed definitions and missing annotations. mypy checks that the annotations
are right. vongole goes first because it is small and 85% annotated already.

## Motivation

CIP-000D left Ruff and a type checker out of scope so that the Python floor could
stay a packaging change. This CIP picks them up.

There is a concrete reason to. CIP-0005 Phase 1 (`3992eee`) split `grain/mppca`
into a subpackage. Two names were not imported in their new modules:

| Function | Missing name |
|---|---|
| `diagnostics.example_phrases_for_soft_topics` | `hashlib` |
| `geometry.component_local_plane` | `weighted_leading_ppca` |

Both raise `NameError` when the affected line runs. The 235 tests pass, because
none reaches those lines. Ruff's `F821` reports both, as does mypy.

## Detailed Description

### Baseline

Measured at `bcd4436`, in the locked environment with the `engine` and `grain`
extras. Ruff counts cover `vongole/` and `tests/`; the others cover `vongole/`.

| Check | Count |
|---|---|
| Undefined names (`F821`) | 2 |
| All Pyflakes rules (`F`), including the two above | 22 |
| Import order (`I`) / modern syntax (`UP`) | 22 / 77 |
| Files `ruff format` would change | 46 of 71 |
| Functions fully annotated | 316 of 372 |
| mypy errors, `check_untyped_defs` | 33 in 13 files |
| mypy errors, also `disallow_untyped_defs` | 94 in 20 files |

### Two tools

Ruff's `ANN` rules check that an annotation is present. They accept a wrong one.
mypy checks annotations against the code. Both are needed.

mypy is preferred to pyright because its per-module overrides suit the gradual
adoption that lynguine and referia need, and it is a plain Python dependency in
`uv.lock`. One checker is used across the three repositories.

### Target configuration

```toml
[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I", "UP", "ANN", "B006", "B904"]
ignore = ["ANN401"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["ANN"]

[tool.mypy]
python_version = "3.12"
files = ["vongole"]
check_untyped_defs = true
disallow_untyped_defs = true

[[tool.mypy.overrides]]
module = ["<untyped third-party packages, listed by name>"]
ignore_missing_imports = true
```

`ANN401` (use of `Any`) is ignored because many seed inputs are `Any` on purpose:
there are 255 uses. Tightening those to array protocols stays out of scope, as in
CIP-000D.

### Rules for annotating

- Do not add `Any` to silence a missing-annotation error. Work out the type, or
  leave the function until someone can.
- Keep annotation changes apart from behaviour changes. A bug found by mypy gets
  its own commit and test.
- Use `# type: ignore[code]` with the code and a reason, never a bare one.

### What this does not change

- **Evidence levels.** L2 in vongole means executable property gates (CIP-0005).
  Passing mypy is not L2 evidence, and admission does not depend on it. lynguine
  CIP-0007 uses L2 for static checks; that difference is left as it is.
- **Admission signatures.** Changing an annotation can change what
  `inspect.signature` returns. The admission and golden tests must pass unchanged.

### Priority

High for phase 1, medium for the rest. vongole has no other CIP that conflicts, and
phase 1 fixes two functions that fail today, so it goes first across the three
repositories. Running the pilot here also tests the settings before lynguine and
referia copy them.

### Decision needed

- **mypy or pyright.** This CIP proposes mypy, for the reasons above. The choice
  applies to all three repositories, so settle it before phase 3. Phases 1 and 2
  do not depend on it.

## Implementation Plan

1. **Correctness gate**: Ruff with `E9`, `F811`, `F821`, `F822`, `F823` and `E722`
   on `vongole` and `tests`, run in CI. Fix the two missing imports, with
   regression tests.
2. **Remaining lint**: `F`, `I`, `UP`, `B006` and `B904`. Check each unused import
   before removing it, in case it is re-exported.
3. **mypy gate**: fix the 33 errors, then run mypy in CI with `check_untyped_defs`
   and the `engine` and `grain` extras installed.
4. **Full annotations**: annotate the remaining 56 functions, then turn on `ANN`
   and `disallow_untyped_defs`.
5. **`py.typed`**: ship the marker, so that lynguine and referia are checked
   against vongole's types.
6. **Format**: one commit of `ruff format`, listed in `.git-blame-ignore-revs`,
   then a CI check.

Use one PR per step.

## Backward Compatibility

No runtime behaviour changes, other than the two functions that currently fail.
Once `py.typed` ships, users who run a type checker may see new errors in their
own code.

## Testing Strategy

- The regression tests fail before the import fixes and pass after them.
- The full suite passes at each step, with no change to goldens or admission.
- `ruff check` and `mypy` run in CI on Python 3.12.

## Related Requirements

No numbered requirement is linked. The nearest is REQ-0001 (verified admission),
but this CIP does not change what admission requires.

## Implementation Status

- [x] Phase 1: correctness gate and import fixes (2026-12-27, PR 50)
- [ ] Phase 2: remaining lint rules
- [ ] Phase 3: mypy gate
- [ ] Phase 4: full annotations
- [ ] Phase 5: `py.typed`
- [ ] Phase 6: format gate

## References

- CIP-0005 Phase 1 (`3992eee`), CIP-000D
- lynguine CIP-0042, referia CIP-0041
- [Ruff rules](https://docs.astral.sh/ruff/rules/)
- [mypy: existing code](https://mypy.readthedocs.io/en/stable/existing_code.html)
