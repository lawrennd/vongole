---
id: "2026-12-27_cip000d-python-floor"
title: "CIP-000D: Raise the Python floor to 3.12 in metadata, CI, and lock"
status: "Completed"
priority: "High"
created: "2026-12-27"
last_updated: "2026-12-27"
category: "infrastructure"
related_cips: ["000D"]
github_prs: [47, 48]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- infrastructure
- vongole
- cip000d
- python-version
- packaging
---

# Task: CIP-000D — Python 3.12 floor

> Implements CIP-000D steps 2–3 (HOW).

## Description

Raise vongole’s supported interpreter floor from `>=3.11.5` to `>=3.12`.
Update classifiers, the test matrix, the publish workflow, and
`uv.lock` `requires-python`. Keep `vongole/evidence/seeds.json` out of
this change.

A partial uncommitted edit of these files already existed on the original
`main` working tree. Re-apply or reuse that floor-only portion; do not
treat the earlier pin drop as complete until the lock-refresh task.

## Acceptance Criteria

- [x] `pyproject.toml` has `requires-python = ">=3.12,<4.0"`
- [x] Classifiers list Python 3.12 and 3.13, and no longer list 3.11
- [x] `.github/workflows/python-tests.yml` matrix is `["3.12", "3.13"]`
- [x] `.github/workflows/publish.yml` uses Python 3.12
- [x] `uv.lock` `requires-python` matches, and 3.11 resolution forks leave the lock
- [x] `vongole/evidence/seeds.json` is unchanged from `HEAD`

## Implementation Notes

- Start from a clean tree on `cip000D-python-312-floor`.
- The earlier local `uv.lock` rewrite only dropped 3.11 markers. That is
  enough for this task if `requires-python` is updated. The lynguine git
  pin stays until the lock-refresh task.
- Do not bump the package version in this task.

## Related

- CIP: 000D
- Lynguine CIP-0022

## Progress Updates

### 2026-12-27

Task created after CIP-000D acceptance.

### 2026-12-27 (implementation)

Floor landed in `pyproject.toml`, both workflows, and `uv.lock`. `seeds.json` restored after the suite.
