---
id: "2026-12-06_cip0005-phase2-evidence"
title: "CIP-0005 Phase 2: regenerate seeds evidence + attach L2 core gate"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0005"]
owner: "lawrennd"
dependencies:
- "2026-12-06_cip0005-phase2-adapters-admit"
tags:
- backlog
- infrastructure
- vongole
- cip0005
- evidence
---

# Task: CIP-0005 Phase 2 — evidence regenerate + L2 attach

## Description

After adapters and qualname moves, regenerate `vongole/evidence/seeds.json`
with `VONGOLE_REVERIFY_L1=1`. Attach gate `mppca-core-properties` v1 as L2
evidence on admitted Layer-2 grain components (not on unregistered core
functions). Completing this task is the last Close criterion for CIP-0005
Phases 1–2.

**Note (2026-12-06):** L1 artefact was refreshed in the adapters PR (propose
admit + `state-passing`). Remaining work is attaching the L2 core-properties
gate and closing CIP-0005 Phases 1–2.

## Acceptance Criteria

- [x] `VONGOLE_REVERIFY_L1=1` regenerates `seeds.json` cleanly *(adapters PR)*
- [x] Default `load_seeds` loads stored L1 without re-fitting grain
- [x] L2 gate `mppca-core-properties` recorded on relevant admitted components
- [x] Full pytest + CIP-0004 gate tests green
- [x] CIP-0005 implementation status Phases 1–2 checkboxes ready to mark done

## Related

- CIP: 0005
- Depends on: `2026-12-06_cip0005-phase2-adapters-admit`
- CIP-0004: `vongole/evidence/`

## Progress Updates

### 2026-12-06

Completed: `attach_stored_higher_gates` + reverify append of
`mppca-core-properties` v1 on `subject_grain_seed_fit` /
`subject_grain_propose_split` / `subject_grain_fit`; `seeds.json` regenerated;
CIP-0005 → Implemented (Phases 1–2).
