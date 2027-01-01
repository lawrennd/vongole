---
id: "2027-01-01_cip000e-format-gate"
title: "CIP-000E: Format with Ruff and check it in CI"
status: "Completed"
priority: "Medium"
created: "2027-01-01"
last_updated: "2027-01-01"
category: "infrastructure"
related_cips: ["000E"]
github_prs: [73]
owner: "lawrennd"
dependencies:
- "2027-01-01_cip000e-full-annotations"
tags:
- backlog
- infrastructure
- vongole
- cip000e
- lint
- ruff
---

# Task: CIP-000E — Format gate

> Implements CIP-000E phase 6 (HOW).

## Description

Run `ruff format` once on `vongole` and `tests`, and check formatting in CI from then on.
At `0f96154`: 51 files would be reformatted, 50 files already formatted.

## Acceptance Criteria

- [x] The formatting is one commit, with nothing else but the evidence it makes stale
- [x] That commit is listed in `.git-blame-ignore-revs`
- [x] CI runs `ruff format --check` on `vongole` and `tests`
- [x] The syntax trees of the formatted files match the originals
- [x] Stored evidence is regenerated, with only code digests and dates changed
- [x] The full test suite, Ruff and ty pass

## Implementation Notes

- No other edits. A `ty: ignore` that formatting moves may need putting back on its line.
- Merge the PR with a merge commit. A squash or rebase changes the commit's hash, and
  `.git-blame-ignore-revs` would then not match it.
- Claims about formatted components become stale. They are for their author to renew.

## Related

- CIP: 000E (phase 6)

## Progress Updates

### 2027-01-01

Task created.

### 2027-01-01 (implementation)

51 files formatted in one commit, which is listed in `.git-blame-ignore-revs`. Their syntax
trees match the originals, and no `ty: ignore` had to move. CI now checks formatting on
Python 3.12 and 3.13. The new step has not run in CI yet.

Evidence is regenerated: 39 of 61 components have a new code digest. No more claims become
stale, so the total stays at 113 of 146.

### 2027-01-01 (CI)

PR 73 passes on Python 3.12 and 3.13, with the format check running. It is merged with a
merge commit, so the hash in `.git-blame-ignore-revs` is right.
