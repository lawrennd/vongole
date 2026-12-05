---
id: "2026-12-05_cip0001-seed-migrate-assessment"
title: "CIP-0001 Phase 2c: Seed-migrate assessment compute into vongole (first pure batch)"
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
- seed
---

# Task: Seed-migrate assessment compute (first pure batch)

> CIP-0001 / lynguine CIP-0007 Phase 2c. Vongole-local seeds only; referia inheritance is Phase 4.

## Description

Admit a first batch of **pure / stdlib** assessment components from the lynguine seed inventory with L0+L1 evidence. Defer extras-heavy families (`nlp`, `llm`, `distance`, `viz`), grain/VQ, and pipeline introspection with explicit reasons. Do **not** update referia inheritance in this task.

## Acceptance Criteria

- [x] Numeric primitives admitted: `add`, `subtract`, `multiply`, `gte`, `isnan`, `matmul`, `dot`, `max`, `len`, `sum`, `next_integer`
- [x] Simple text helpers admitted without spaCy: `word_count`, `paragraph_split`, `return_longest`, `return_shortest`, `list_lengths`
- [x] No seed uses bound methods or context-bound callables
- [x] Deferred inventory rows listed with reasons (extras / referia-(1) / later batch)
- [x] Unit tests exercise seed resolution under restricted profile

## Implementation Notes

- `word_count` uses a pure stdlib splitter (not spaCy) so bootstrap needs no `vongole[nlp]`
- Referia double-registration cleanup tracked on lynguine/referia Phase 4
- Batch further families in follow-up commits
- Deferred list: `vongole/seeds.py` (`DEFERRED_SEEDS`)

## Related

- CIP: 0001
- Inventory: lynguine `cip/cip0007/seed-inventory.md`

## Progress Updates

### 2026-12-05

Task created on CIP-0001 Accept.

### 2026-12-05

Completed: 16 pure seeds admitted via `load_seeds()`; deferred inventory documented; tests in `tests/test_seeds.py` and harness.
