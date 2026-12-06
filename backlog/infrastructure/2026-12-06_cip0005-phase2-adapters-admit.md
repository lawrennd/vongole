---
id: "2026-12-06_cip0005-phase2-adapters-admit"
title: "CIP-0005 Phase 2: adapters, state-passing, admit propose_split"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0005"]
owner: "lawrennd"
dependencies:
- "2026-12-06_cip0005-phase2-transitions"
tags:
- backlog
- infrastructure
- vongole
- cip0005
- grain
- admission
---

# Task: CIP-0005 Phase 2 — adapters + admission boundary

## Description

Rewrite `subject_grain_seed_fit` / `propose_split` / `confirm_split` /
`undo_split` as thin adapters over transitions; **tuple shapes unchanged**.
Re-admit grain components with `effect="state-passing"`. Admit
`subject_grain_propose_split`; remove it from `_DROPPED_WAVE_E_UX` (CIP-0003
UX drop narrowed to buttons / naming — interaction stays referia-only).
`subject_grain_name_focus_topic` and `subject_grain_ensure_seed_names` remain
dropped. Adapter round-trip: fields → TopicCatalogue → fields identity.

## Acceptance Criteria

- [x] Adapters preserve admitted names, signatures, and return shapes
- [x] Grain Wave E components use `effect="state-passing"`
- [x] `subject_grain_propose_split` admitted; `_DROPPED_WAVE_E_UX` updated
- [x] Restricted harness resolves propose under restricted profile
- [x] Adapter round-trip tests on representative rows
- [x] Naming UX drops still present for name_focus / ensure_seed_names

## Related

- CIP: 0005
- Depends on: `2026-12-06_cip0005-phase2-transitions`
- Blocks: `2026-12-06_cip0005-phase2-evidence`

## Progress Updates

### 2026-12-06
Completed on `cip0005-phase2-adapters`. Evidence artefact regenerated for the
new propose admit; L2 gate attach remains on the evidence task.
