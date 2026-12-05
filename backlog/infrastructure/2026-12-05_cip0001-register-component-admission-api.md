---
id: "2026-12-05_cip0001-register-component-admission-api"
title: "CIP-0001 Phase 2b: Implement register_component admission API (L0/L1 gates)"
status: "Completed"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-05"
category: "infrastructure"
related_cips: ["0001"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- infrastructure
- vongole
- cip0001
- phase2
- verification
---

# Task: register_component admission API

> CIP-0001 / lynguine CIP-0007 Phase 2b. Registry model from lynguine `cip/cip0007/verification.md`.

## Description

Land `register_component` so admitted components separate identity, spec, implementation(s), and evidence. Initial gates: L0 declared spec, L1 property tests + restricted-harness hooks, import allowlist, reject shadowing / bound methods / context-bound callables.

## Acceptance Criteria

- [x] Admission API validates machine-readable specs (signature modes, effect class, extras)
- [x] Rejects name shadowing of lynguine access compute names
- [x] Rejects bound methods and context-bound registrations
- [x] Records evidence tuples `(level, gate id, gate version, date, artefact)` per implementation
- [x] Unit tests cover accept/reject paths without requiring full seed migration

## Implementation Notes

- Evidence stored in-package alongside the registry (`vongole/registry.py`)
- L2–L4 are out of scope except extension points
- Does not wait on lynguine CIP-0011 Close

## Related

- CIP: 0001
- Cross-repo: lynguine CIP-0007 Phase 2b

## Progress Updates

### 2026-12-05

Task created on CIP-0001 Accept. Implementation started.

### 2026-12-05

Completed: `register_component` / Spec / Property / Evidence landed with L0/L1 gates; tests in `tests/test_admission.py`.
