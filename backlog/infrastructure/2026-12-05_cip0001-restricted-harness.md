---
id: "2026-12-05_cip0001-restricted-harness"
title: "CIP-0001 Phase 2d: Restricted harness in vongole (no referia dependency)"
status: "Completed"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-05"
category: "infrastructure"
related_cips: ["0001"]
owner: "lawrennd"
dependencies:
- "2026-12-05_cip0001-register-component-admission-api"
tags:
- backlog
- infrastructure
- vongole
- cip0001
- phase2
- harness
---

# Task: Vongole restricted harness

> CIP-0001 / lynguine CIP-0007 Phase 2d. Evidence L1 runs here; production sole-mode flip is Phase 5.

## Description

Implement a harness that executes admitted components under the restricted profile (lynguine access + vongole-admitted only). No referia import. Fail closed on unknown names. Document recorded-response hooks for future `external` / LLM components.

## Acceptance Criteria

- [x] Harness runs without referia installed
- [x] Rejects / fails clearly on non-admitted function names
- [x] `Compute(compute_profile="restricted")` selects restricted resolution
- [x] Fixture pattern used for at least one pure seed
- [x] Hook / stub path for recorded LLM responses documented
- [x] CI runs harness smoke alongside unit tests

## Implementation Notes

- Profile id: `restricted` (canonical per lynguine `restricted-referia.md`)
- Landed with the first pure seed batch (`vongole/harness.py`, `vongole/assess/compute.py`)
- Does not wait on CIP-0011 Close; does not claim honest phase dispatch
- CI: `.github/workflows/python-tests.yml` runs full pytest (includes `tests/test_harness.py`)

## Related

- CIP: 0001
- Design: lynguine `cip/cip0007/verification.md`, `restricted-referia.md`

## Progress Updates

### 2026-12-05

Task created on CIP-0001 Accept.

### 2026-12-05

Completed: restricted profile Compute, harness helpers, recorded-response stub, harness tests; CI already executes pytest.
