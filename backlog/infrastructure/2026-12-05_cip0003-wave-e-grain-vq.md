---
id: "2026-12-05_cip0003-wave-e-grain-vq"
title: "CIP-0003 Wave E: grain/VQ admissions or drop-from-YAML"
status: "Completed"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0003"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- infrastructure
- vongole
- cip0003
- grain
---

# Task: CIP-0003 Wave E — grain / VQ

## Description

Admit or explicitly drop the remaining `subject_*` / VQ deferred seeds. UX names (`propose_split`, `name_focus_topic`, `ensure_seed_names`) may stay out of YAML (bucket C).

## Acceptance Criteria

- [x] Each `subject_*` / `subject_vq_*` name is either admitted with L0+L1 or removed from `DEFERRED_SEEDS` with a documented drop reason
- [x] Restricted harness covers admitted names
- [x] CIP-0003 Close policy unblocked for grain

## Related

- CIP: 0003

## Progress Updates

### 2026-12-05

Created when Accepting CIP-0003; Waves A–D landed in `0.1.0a4`.

### 2026-12-06

Wave E landed: admitted VQ + grain fit/reset/seed/confirm/undo; dropped bucket-C UX names from `DEFERRED_SEEDS` with CIP-001E reasons. Implementation under `vongole/functions/grain/` (plotly stubs; `vongole[grain]` for sklearn).
