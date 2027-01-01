---
id: "2027-01-01_cip000e-full-annotations"
title: "CIP-000E: Annotate the remaining functions and turn on ANN"
status: "Completed"
priority: "Medium"
created: "2027-01-01"
last_updated: "2027-01-01"
category: "infrastructure"
related_cips: ["000E"]
github_prs: [71]
owner: "lawrennd"
dependencies:
- "2026-12-27_cip000e-ty-gate"
- "2027-01-01_cip000e-remaining-lint"
tags:
- backlog
- infrastructure
- vongole
- cip000e
- typing
- ruff
---

# Task: CIP-000E — Full annotations

> Implements CIP-000E phase 4 (HOW).

## Description

Annotate the functions in `vongole` that are not fully annotated, then have Ruff require
annotations (`ANN`). ty can say little about a parameter with no annotation, so this also
widens what the type gate catches.

At `36abcda`, Ruff 0.17.8 reports 182 findings in 15 files. 147 are parameters without an
annotation.

## Acceptance Criteria

- [x] `pyproject.toml` selects `ANN`, except `ANN401`, and exempts `tests`
- [x] `uv run ruff check vongole tests` and `uv run ty check` pass
- [x] Each type comes from how the value is used
- [x] Any new `Any` is for a value whose type is not known, not to silence a finding
- [x] Only annotations and the imports they need change
- [x] Stored evidence is regenerated, with only code digests and dates changed
- [x] The full test suite passes, with goldens, examples and specs unchanged

## Implementation Notes

- Array inputs that go to `np.asarray` are `ArrayLike`. Values that are accepted and not
  used are `object`.
- Existing uses of `Any` stay as they are, as decided in CIP-000E.
- A bug found by ty gets its own task, commit and test.
- No `ruff format` (phase 6).
- Claims about edited components become stale. They are for their author to renew.

## Related

- CIP: 000E (phase 4)
- lynguine CIP-0042, which has `ANN` on for `lynguine/security`

## Progress Updates

### 2027-01-01

Task created.

### 2027-01-01 (implementation)

All 182 findings cleared and `ANN` turned on. With annotations and imports removed, the
syntax trees of the 17 edited files match the originals.

ty reported no live bug in `vongole`. Five calls carry a named `ty: ignore` with a reason.
Four are safe or handled. The fifth marks a fault that was there before, recorded in
`2027-01-01_reconstruction-refuses-arrays`. ty was also run once on `tests` and on
referia's code, before and after, to compare the new types with real calls.

`Any` is used for arguments passed on unchanged, and for values from objects that are
themselves `Any`, such as an injected client.

Evidence is regenerated: 40 of 61 components have a new code digest. 15 more claims are
stale, which makes 113 of 146.

### 2027-01-01 (CI)

PR 71 passes on Python 3.12 and 3.13, with `ANN` on, and is merged.
