---
id: "2026-12-05_populate-family-extras-deferred-seeds"
title: "Populate vongole family extras when deferred seed batches land"
status: "Completed"
priority: "Medium"
created: "2026-12-05"
last_updated: "2026-12-05"
category: "infrastructure"
related_cips: ["0001", "0003"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- infrastructure
- vongole
- extras
- seed
---

# Task: Populate family extras for deferred seeds

> Spawned after CIP-0001 Close. Does not reopen CIP-0001; may become a follow-on CIP if scope grows.

## Description

`nlp`, `llm`, `distance`, and `viz` extras are declared but empty. When deferred inventory rows in `vongole/seeds.py` (`DEFERRED_SEEDS`) are admitted, fill the corresponding extras and wire optional imports so restricted resolution fails with an actionable “install vongole[extra]” message.

## Acceptance Criteria

- [x] Extra packages declared with real dependency pins when first seed in that family is admitted
- [x] Restricted / admission errors name the missing extra
- [x] Deferred list shrinks with reasons updated as rows move to admitted
- [x] Tests cover at least one optional-extra path (skip or mark if heavy deps unavailable in CI)

## Implementation Notes

- Prefer a new CIP if multiple families land together
- Referia inheritance remains CIP-0007 Phase 4, not this task

## Related

- CIP: 0001 (Closed; follow-up only)
- Cross-repo: lynguine CIP-0007 seed inventory

## Progress Updates

### 2026-12-05

Task created on CIP-0001 Close.

### 2026-12-05 (Completed via CIP-0003)

`nlp` / `llm` / `viz` pins landed with Waves B–D; fallbacks keep default CI green without extras.
