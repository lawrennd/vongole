---
id: "2026-12-06_cip0004-stored-evidence"
title: "CIP-0004: Stored evidence artefact + runtime load / reverify"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0004"]
owner: "lawrennd"
dependencies:
- "2026-12-06_cip0004-l1-example-keys"
tags:
- backlog
- infrastructure
- vongole
- cip0004
- evidence
---

# Task: CIP-0004 — stored evidence

## Description

CI (or an admission script) runs L0/L1 and writes a versioned artefact. Runtime `load_seeds()` loads and verifies that record by default; `VONGOLE_REVERIFY_L1=1` re-runs gates. Import must not re-execute grain fits.

## Acceptance Criteria

- [x] Evidence artefact checked in or generated in CI with hash of examples + impl identity
- [x] Default import loads evidence without re-running property examples
- [x] Reverify env/flag path documented and tested
- [x] README / harness notes updated for L0/L1 semantics

## Related

- CIP: 0004

## Progress Updates

### 2026-12-06
`vongole/evidence/` package + `seeds.json`; `load_seeds` attaches stored L1 unless `VONGOLE_REVERIFY_L1=1`.
