---
id: "2026-12-20_cip000a-staged-candidates"
title: "Implement CIP-000A staged candidate compute registry, development profile, and CLI report"
status: "Completed"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["000A"]
owner: "Neil D. Lawrence"
dependencies: []
tags:
- backlog
- candidates
- profiles
- registry
---

# Task: Implement CIP-000A staged candidate compute registry, development profile, and CLI report

## Description

Implement `vongole/candidates.py`, `PROFILE_DEVELOPMENT` in `vongole.assess.compute.Compute`, candidate-aware internal figure stubs in `vongole/functions/grain/figures.py`, `make_development_compute` in `vongole/harness.py`, and `vongole candidates report` CLI.

## Acceptance Criteria

- [x] `@candidate` decorator validates `Spec`, rejects bound methods and shadows of admitted vongole / lynguine access names, runs L0 `check_spec_signature`, and stores entries in `_CANDIDATES` (never `_REGISTRY`)
- [x] `load_candidate_paths` enforces confinement inside `project_root` (refusing `..` traversal and external symlinks)
- [x] `Compute` supports `compute_profile="development"` with operator `candidate_paths`, refuses interface-level escalation, tracks `candidates_used()`, and raises candidate-specific errors under `restricted` and `unrestricted`
- [x] Grain figure stubs delegate to candidates only inside a `development` compute resolution scope
- [x] `vongole candidates report` lists loaded candidates, origins, Specs, and promotion requirements

## Implementation Notes

Implemented across `vongole/candidates.py`, `vongole/assess/compute.py`, `vongole/functions/grain/figures.py`, `vongole/harness.py`, and `vongole/__main__.py`, tested in `tests/test_cip000a_candidates.py`.

## Related

- CIP: 000A

## Progress Updates

### 2026-12-20
Task created, implemented, and verified with unit tests.
