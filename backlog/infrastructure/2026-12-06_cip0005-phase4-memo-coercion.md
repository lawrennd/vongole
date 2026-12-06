---
id: "2026-12-06_cip0005-phase4-memo-coercion"
title: "CIP-0005 Phase 4: memoisation + Spec coercion"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0005"]
owner: "lawrennd"
dependencies:
- "2026-12-06_cip0005-phase3-named-outputs"
tags:
- backlog
- infrastructure
- vongole
- cip0005
- grain
- lynguine-cip001F
---

# Task: CIP-0005 Phase 4 — memoisation + Spec coercion

## Description

Wire `vongole.Compute.resolve_arg_types` to admitted `Spec.inputs` for
lynguine CIP-001F coercion. Remove per-function `force_refit` skip logic and
soft `_coerce_*` / `_as_*` helpers from grain/VQ (keep `force_refit` as an
accepted unused argument for one alpha).

## Acceptance Criteria

- [x] `Compute.resolve_arg_types` returns Spec inputs for admitted names
- [x] Grain/VQ skip-if-already-fit branches removed
- [x] Soft `_coerce_*` / `_as_*` knobs removed from subjects / vq
- [x] `force_refit` still accepted on Specs / signatures (ignored)
- [x] Tests cover `resolve_arg_types` and record returns without skip path

## Related

- CIP: 0005
- Unblocked by: lynguine CIP-001F Caps 2–3

## Progress Updates

### 2026-12-06
Implemented on `cip0005-phase3-engine-contract`.
