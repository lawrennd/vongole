---
id: "2026-12-06_cip0004-l1-example-keys"
title: "CIP-0004: Refuse undeclared L1 example keys; align grain Specs"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0004"]
owner: "lawrennd"
dependencies:
- "2026-12-06_cip0004-l0-signature-check"
tags:
- backlog
- infrastructure
- vongole
- cip0004
- admission
---

# Task: CIP-0004 — L1 example key honesty

## Description

Stop silently dropping example keys not in `Spec.inputs`. Expand grain/VQ Spec.inputs (or trim examples) so intended knobs (`n_vq`, `cluster_method`, `seed`, …) are declared. Keep `l1_call_kwargs` as the only non-Spec L1 injection path.

## Acceptance Criteria

- [x] Undeclared example key → `AdmissionError` naming the key
- [x] Grain/VQ L1 examples either match Spec or Spec grows to include knobs
- [x] Regression test that silent-drop cannot recur

## Related

- CIP: 0004

## Progress Updates

### 2026-12-06
`_run_l1_properties` refuses undeclared keys; grain/VQ Specs expanded in `seeds.py`.
