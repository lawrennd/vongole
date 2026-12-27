---
id: "2026-12-27_cip000d-verify-pr"
title: "CIP-000D: Verify on 3.12 and 3.13, then open the PR"
status: "Completed"
priority: "High"
created: "2026-12-27"
last_updated: "2026-12-27"
category: "infrastructure"
related_cips: ["000D"]
github_prs: [47, 48]
owner: "lawrennd"
dependencies:
- "2026-12-27_cip000d-python-floor"
- "2026-12-27_cip000d-lock-liquid3"
tags:
- backlog
- infrastructure
- vongole
- cip000d
- testing
---

# Task: CIP-000D — verify and open the PR

> Implements CIP-000D steps 2, 6, and 7 (HOW).

## Description

Confirm the floor and lock refresh on Python 3.12 and 3.13, keep
`seeds.json` out of the diff, and open the vongole PR. Sibling floor PRs
in referia and study installers stay in their own repositories.

## Acceptance Criteria

- [x] `uv sync --group dev --extra engine --extra grain` succeeds on 3.12 and 3.13
- [x] Import smokes and `uv run pytest` pass on both versions
- [x] After the suite, `git status` does not show `vongole/evidence/seeds.json`
- [x] The PR contains the floor, lock, and pin changes, and omits seeds date churn
- [x] CIP-000D implementation checklist is updated for the landed work

## Implementation Notes

- Restore `seeds.json` if a local test run rewrites `recorded` dates.
- The optional typing task may land in the same PR or a follow-up.
- Do not bump or publish a release in this task unless a later release
  CIP asks for it.

## Related

- CIP: 000D
- Backlog: `2026-12-21_seeds-json-date-churn`
- Depends on: `2026-12-27_cip000d-python-floor`, `2026-12-27_cip000d-lock-liquid3`

## Progress Updates

### 2026-12-27

Task created after CIP-000D acceptance.

### 2026-12-27 (verification)

`uv run pytest`: 235 passed on Python 3.12.8 and 3.13.1, with Liquid 3.0.0. `seeds.json` restored after each run. PR not opened yet.

### 2026-12-27 (re-verify after relock)

After locking lynguine `58859e01`, import smokes and `uv run pytest` passed again: 235 tests on Python 3.12.8 and 3.13.1, Liquid 3.0.0. `seeds.json` date churn restored. PR still not opened.

### 2026-12-27 (PR)

Opened https://github.com/lawrennd/vongole/pull/47 with the floor, lock, pin drop, typing, and backlog tasks. `seeds.json` is not in the diff. Task marked Completed.
