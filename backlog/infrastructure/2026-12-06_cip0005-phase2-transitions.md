---
id: "2026-12-06_cip0005-phase2-transitions"
title: "CIP-0005 Phase 2: TopicCatalogue / SplitProposal + transitions"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0005"]
owner: "lawrennd"
dependencies:
- "2026-12-06_cip0005-phase1-golden-l2"
tags:
- backlog
- infrastructure
- vongole
- cip0005
- grain
- transitions
---

# Task: CIP-0005 Phase 2 — catalogue values + transitions

## Description

Add `TopicCatalogue`, `SplitProposal`, transitions (`grain_seed`,
`grain_propose_split`, `grain_confirm`, `grain_undo`, `grain_relabel`), and
derived views under `vongole/functions/grain/transitions/` (Accept: not
`grain/catalogue/`). Existing `grain/catalogue.py` helpers stay for Phase 2.

## Acceptance Criteria

- [x] Frozen dataclasses + transition functions live under `grain/transitions/`
- [x] Derived views: `topic_tree_markdown`, `topic_local_planes` (pure; not stored state)
- [x] Transition property tests: undo/confirm identities, genealogy, tree keys
- [x] Soft ~400-line module guard under `grain/transitions/`

## Related

- CIP: 0005
- Depends on: `2026-12-06_cip0005-phase1-golden-l2`
- Blocks: `2026-12-06_cip0005-phase2-adapters-admit`
- Related: `2026-12-06_cip0005-catalogue-naming-tidy` (optional fold after Close)

## Progress Updates

### 2026-12-06
Completed on `cip0005-phase2-transitions`: package + property tests; subjects
still wrap the pre-transition tuple surface until the adapters task.
