---
id: "2026-12-21_seeds-json-date-churn"
title: "Running the test suite rewrites recorded dates in evidence/seeds.json"
status: "Proposed"
priority: "Low"
created: "2026-12-21"
last_updated: "2026-12-21"
category: "bugs"
related_cips: ["0005"]
owner: "Neil Lawrence"
dependencies: []
tags:
- backlog
- evidence
- testing
---

# Task: Stop test runs rewriting `evidence/seeds.json`

> **Note**: Backlog tasks are DOING the work defined in CIPs (HOW).

## Description

Running the vongole test suite on a new day leaves `vongole/evidence/seeds.json`
modified: every gate's `recorded` field is rewritten to the current date
(`vongole/seeds.py` stores `ev.recorded.isoformat()`). The content hash fields
(`examples_sha256` and similar) do not change, so the diff is pure date noise.

The effect is that `git status` is dirty after every test run, the file has to
be restored by hand before committing, and it is easy to commit a spurious
date change by accident. This surfaced during the 2026-12-21 worktree cleanup,
where the file had to be reverted after each test run.

## Acceptance Criteria

- [ ] Running the full test suite leaves `git status` clean on an unchanged tree.
- [ ] `recorded` changes only when the evidence it describes changes
      (for example when `examples_sha256` or the gate version changes).
- [ ] The stored-evidence contract from CIP-0005 is unchanged, and consumers of
      `recorded` still work.
- [ ] A test fails if re-recording identical evidence modifies the file.

## Implementation Notes

- Find which test or fixture triggers the write (check `vongole/evidence/__init__.py`
  and `vongole/seeds.py`, and any session-scoped fixture that calls the seed
  recording path).
- Options: keep the existing `recorded` value when the evidence hash is
  unchanged; or write to a temporary path under test and leave the tracked file
  alone.
- Prefer the first option, since it keeps `seeds.json` an honest record of when
  evidence was last established.

## Related

- CIP: 0005 (stored evidence)
- Backlog: `backlog/infrastructure/2026-12-06_cip0005-phase2-evidence.md`

## Progress Updates

### 2026-12-21

Task created with Proposed status after the file was reverted repeatedly
during cleanup.
