---
id: "2026-12-06_cip0005-catalogue-naming-tidy"
title: "CIP-0005 follow-up: resolve catalogue.py vs TopicCatalogue naming"
status: "Ready"
priority: "Medium"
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
- naming
---

# Task: CIP-0005 — catalogue naming tidy

## Description

Accept put transitions in `grain/transitions/` to avoid a package clash with
`grain/catalogue.py`, but two “catalogue” concepts remain: helper module
`catalogue.py` and type `TopicCatalogue` in `transitions/`. After Phase 2
Close, either fold helpers into `transitions/` (thin re-export shim from
`catalogue.py`) or rename the type / module so one word does not mean two
homes. Not a Close blocker for CIP-0005.

## Acceptance Criteria

- [ ] Single preferred home for catalogue helpers documented in code
- [ ] Imports updated; no dual public APIs without shim
- [ ] Soft size guard still held
- [ ] Tests green

## Related

- CIP: 0005
- Depends on: `2026-12-06_cip0005-phase2-evidence` (after Close preferred)
