---
id: "2027-01-01_reconstruction-refuses-arrays"
title: "Reconstruction functions fail on array columns, except where quotes are given"
status: "Completed"
priority: "Low"
created: "2027-01-01"
last_updated: "2027-01-01"
category: "bugs"
related_cips: ["0006"]
github_prs: [74]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- bugs
- vongole
- cip0006
---

# Task: Reconstruction functions fail on array columns, except where quotes are given

## Description

`run_basis_reconstruction` accepts a numpy array for `phrases` when `quotes` or
`unit_texts` is given, and a test covers that. Without them it raises
`ValueError: The truth value of an array with more than one element is ambiguous`, because
`run_kind_reconstruction` uses `phrases or []`.

Found by ty while adding annotations (CIP-000E phase 4). Nothing is known to depend on it.

## Acceptance Criteria

- [x] `run_basis_reconstruction` gives the same result for a list and an array, with and
      without `quotes`
- [x] The `ty: ignore` that refers to this task is removed
- [x] Other uses of `or []` on columns in `vongole.functions` are checked

## Implementation Notes

- The fix changes source that evidence covers, so evidence needs regenerating and claims
  about those components become stale.

## Related

- CIP: 0006

## Progress Updates

### 2027-01-01

Task created.

### 2027-01-01 (fix)

`run_kind_reconstruction`, `collapse_basis_labels` and `run_lens_reconstruction` had the
same fault, so an array of `kinds` failed too. All now go through one helper that only
treats `None` as missing. Five new tests failed before the fix and pass after it. The
`ty: ignore` is removed.

The check of other modules found five more functions with the fault. They are in
`2027-01-01_compare-functions-refuse-arrays`.

Evidence is regenerated for the four components that use `verify.py`. No more claims
become stale.

### 2027-01-01 (CI)

PR 74 passes on Python 3.12 and 3.13, and is merged.
