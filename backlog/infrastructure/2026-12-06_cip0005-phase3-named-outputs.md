---
id: "2026-12-06_cip0005-phase3-named-outputs"
title: "CIP-0005 Phase 3: named multi-output records"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0005"]
owner: "lawrennd"
dependencies:
- "2026-12-06_cip0005-phase2-evidence"
tags:
- backlog
- infrastructure
- vongole
- cip0005
- grain
- lynguine-cip001F
---

# Task: CIP-0005 Phase 3 — named multi-output records

## Description

Once lynguine CIP-001F named multi-output landed: adapters return
name→value mappings; `Spec.outputs` become typed maps; delete `_*_fields`
packers; replace L1 tuple-length properties with field-key checks.

## Acceptance Criteria

- [x] `subject_grain_*` / `subject_vq_fit` return `Mapping` records
- [x] Wave E `Spec.outputs` are typed name→type maps
- [x] Packers (`_seed_fit_fields` / `_pack_catalogue` tuple form) removed
- [x] L1 properties assert required keys
- [x] Tests cover seed / propose / confirm / undo / vq record shapes

## Related

- CIP: 0005
- Unblocked by: lynguine CIP-001F Cap 1
- Blocks: `2026-12-06_cip0005-phase4-memo-coercion`

## Progress Updates

### 2026-12-06
Implemented on `cip0005-phase3-engine-contract`; L1 reverify green.
