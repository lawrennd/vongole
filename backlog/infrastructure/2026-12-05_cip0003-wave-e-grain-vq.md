---
id: "2026-12-05_cip0003-wave-e-grain-vq"
title: "CIP-0003 Wave E: grain/VQ admissions or drop-from-YAML"
status: "Ready"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-05"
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

- [ ] Each `subject_*` / `subject_vq_*` name is either admitted with L0+L1 or removed from `DEFERRED_SEEDS` with a documented drop reason
- [ ] Restricted harness covers admitted names
- [ ] CIP-0003 Close policy unblocked for grain

## Related

- CIP: 0003

## Progress Updates

### 2026-12-05

Created when Accepting CIP-0003; Waves A–D landed in `0.1.0a4`.
