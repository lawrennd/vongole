---
author: "Neil D. Lawrence"
created: "2026-12-27"
id: "000E"
last_updated: "2027-01-01"
status: "Implemented"
branch: "cip000E-format"
compressed: false
related_requirements: []
related_cips: ["0005", "0007", "000D"]
tags:
- cip
- lint
- ruff
- typing
- ty
title: "Lint and static type checks for vongole"
---

# CIP-000E: Lint and static type checks for vongole

> **Cross-repo note**: This is the pilot. lynguine CIP-0042 and referia CIP-0041
> are the matching plans, and reuse the tool choice and shared settings made here.

## Status

- [x] Proposed - Initial idea documented
- [x] Accepted - Approved, ready to start work
- [x] In Progress - Actively being implemented
- [x] Implemented - Work complete, awaiting verification
- [ ] Closed - Verified and complete
- [ ] Rejected - Will not be implemented (add reason, use superseded_by if replaced)
- [ ] Deferred - Postponed (use blocked_by field to indicate blocker)

## Summary

Add Ruff and ty to vongole and run both in CI. Ruff finds undefined names,
shadowed definitions and missing annotations. ty checks that the annotations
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
none reaches those lines. Ruff's `F821` reports both, as does ty.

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
| ty findings (`ty` 1.5.0) | 40 in 13 of 48 files |

Five of the ty findings are optional packages that the environment does not install.

### Two tools

Ruff's `ANN` rules check that an annotation is present. They accept a wrong one.
ty checks annotations against the code. Both are needed.

### Why ty

This CIP first proposed mypy. That was changed on 2026-12-27, after comparing the
checkers on these repositories. ty 1.0 was released on 2026-12-01.

| | mypy 2.5.0 | ty 1.5.0 |
|---|---|---|
| Time on referia, no cache | 21 s | 1 s |
| Checks calls into a package without `py.typed` | no | yes |
| Exemptions for files not yet clean | yes | yes |
| Checks unannotated functions | with an option | by default |

The second row decides it. referia calls lynguine and lynguine calls vongole, and none
of them ships `py.typed` yet. mypy treats those calls as unknown. ty reports a missing
argument in them today.

Other options:

- **Pyrefly** passes more of the typing conformance suite, but reported nothing on a
  small test with six errors until it is configured.
- **pyright** needs Node.js, and took over 11 seconds on vongole.

Risks, and what limits them:

- **ty is new.** A minor release may report new errors, so pin one minor version and
  upgrade in its own PR.
- **Its baseline file is a preview feature.** Use per-file exemptions instead.
- **It misses some things mypy finds.** In referia's `routes.py`, mypy reports
  arithmetic on a possible `None` that ty does not.

One checker is used across the three repositories. Annotations are not tied to a
checker, so a later change would be cheap.

### Target configuration

```toml
[tool.ruff.lint]
select = ["E4", "E7", "E9", "F", "I", "UP", "ANN", "B006", "B904"]
ignore = ["ANN401"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["ANN"]

[tool.ty.src]
include = ["vongole"]

[tool.ty.environment]
python-version = "3.12"
```

ty has no setting that requires annotations, so Ruff's `ANN` rules do that.

`ANN401` (use of `Any`) is ignored because many seed inputs are `Any` on purpose:
there are 255 uses. Tightening those to array protocols stays out of scope, as in
CIP-000D.

### Rules for annotating

- Do not add `Any` to silence a missing-annotation error. Work out the type, or
  leave the function until someone can.
- Keep annotation changes apart from behaviour changes. A bug found by ty gets
  its own commit and test.
- Use `# ty: ignore[rule]` with the rule and a reason, never a bare one.

### What this does not change

- **Evidence levels.** L2 in vongole means executable property gates (CIP-0005).
  Passing ty is not L2 evidence, and admission does not depend on it. lynguine
  CIP-0007 uses L2 for static checks; that difference is left as it is.
- **Admission signatures.** Changing an annotation can change what
  `inspect.signature` returns. The admission and golden tests must pass unchanged.

### Priority

High for phase 1, medium for the rest. vongole has no other CIP that conflicts, and
phase 1 fixes two functions that fail today, so it goes first across the three
repositories. Running the pilot here also tests the settings before lynguine and
referia copy them.

### Decision made

- **ty**, on 2026-12-27, for all three repositories. See "Why ty".

## Implementation Plan

1. **Correctness gate**: Ruff with `E9`, `F811`, `F821`, `F822`, `F823` and `E722`
   on `vongole` and `tests`, run in CI. Fix the two missing imports, with
   regression tests.
2. **Remaining lint**: `F`, `I`, `UP`, `B006` and `B904`. Check each unused import
   before removing it, in case it is re-exported.
3. **ty gate**: clear the findings, then run ty in CI with the `engine` and `grain`
   extras installed. List optional packages that are not installed by name.
4. **Full annotations**: annotate the remaining 56 functions, then turn on `ANN`.
5. **`py.typed`**: ship the marker, for users who check with mypy or pyright. ty does
   not need it.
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
- `ruff check` and `ty check` run in CI on Python 3.12.

## Related Requirements

No numbered requirement is linked. The nearest is REQ-0001 (verified admission),
but this CIP does not change what admission requires.

## Implementation Status

- [x] Phase 1: correctness gate and import fixes (2026-12-27, PR 50)
- [x] Phase 2: remaining lint rules (2027-01-01, PR 70)
- [x] Phase 3: ty gate (2026-12-27, PR 53)
- [x] Phase 4: full annotations (2027-01-01, PR 71)
- [x] Phase 5: `py.typed` (2027-01-01, PR 72)
- [x] Phase 6: format gate (2027-01-01, PR 73)

## References

- CIP-0005 Phase 1 (`3992eee`), CIP-000D
- lynguine CIP-0042, referia CIP-0041
- [Ruff rules](https://docs.astral.sh/ruff/rules/)
- [ty configuration](https://docs.astral.sh/ty/reference/configuration/)
- [ty versioning](https://docs.astral.sh/ty/reference/versioning/)
