---
id: "2026-12-30_study-source-digests"
title: "Digests of the code behind a study's candidates"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2027-01-01"
category: "features"
related_cips: ["000A", "000F"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- candidates
- provenance
---

# Task: Digests of the code behind a study's candidates

## Description

Stored evidence is tied to its code by `vongole/evidence/digest.py`, which follows imports
between `vongole.functions` modules. A study's candidates (CIP-000A) have nothing like it.
referia needs it to record which code a result came from and to notice when that code changes
(its task `2026-12-30_study-code-changes-not-noticed`).

Extend the same import-following to files under a study's root, so there is one copy of the
logic. CIP-000F needs something similar for organisations' packages.

## Acceptance Criteria

- [x] The files a candidate depends on are found, with a SHA-256 for each, without importing them
- [x] Imports inside functions, relative imports and imports between helpers are followed
- [x] A package's `__init__` is left out unless a name is imported from it
- [x] Candidates declared in a file can be listed without importing it
- [x] The digest of a loaded module is that of the version loaded, even if its file has changed since
- [x] The digests of `vongole` components do not change
- [x] Ruff, ty and the full test suite pass

## Implementation Notes

- `vongole.evidence.study`: `study_sources`, `read_study_source`
- `vongole.candidates`: `candidate_files`, `loaded_study_sources`
- Loading candidates again reloads their files but not the helpers they import, so the version in
  use can differ from the one on disk. `loaded_study_sources` gives the version in use.

## Related

- CIP: 000A, 000F

## Progress Updates

### 2026-12-30

Added on branch `study-source-digests`.

### 2027-01-01 (completed)

Merged in PR 65, with CI passing on Python 3.12 and 3.13.
