---
id: "2027-01-01_cip000e-format-gate"
title: "CIP-000E: Format with Ruff and check it in CI"
status: "In Progress"
priority: "Medium"
created: "2027-01-01"
last_updated: "2027-01-01"
category: "infrastructure"
related_cips: ["000E"]
github_prs: []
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

- [ ] The formatting is one commit, with nothing else but the evidence it makes stale
- [ ] That commit is listed in `.git-blame-ignore-revs`
- [ ] CI runs `ruff format --check` on `vongole` and `tests`
- [ ] The syntax trees of the formatted files match the originals
- [ ] Stored evidence is regenerated, with only code digests and dates changed
- [ ] The full test suite, Ruff and ty pass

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
