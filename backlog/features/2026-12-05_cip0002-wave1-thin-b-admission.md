---
id: "2026-12-05_cip0002-wave1-thin-b-admission"
title: "CIP-0002 Wave 1: Admit thin bucket-B free functions"
status: "Completed"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-05"
category: "features"
related_cips: ["0002"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- features
- vongole
- cip0002
- phase5
- admission
---

# Task: Wave 1 thin B admissions

> lynguine CIP-001E Wave 1 bucket **B** names that are pure / explicitly parameterized.

## Description

Admit these free functions into the vongole registry with L0+L1 evidence and restricted-harness coverage:

- `run_wordlist_floor`
- `run_question_type_stress`
- `pipeline_dag_figure`
- `pipeline_stage_params_md`
- `named_store_status`

## Acceptance Criteria

- [x] Each name resolves via `run_restricted` / restricted `Compute`
- [x] Spec + L1 properties recorded; bound-method refusal still holds
- [x] Implementations live under `vongole.functions.*` (no referia import)
- [x] `DEFERRED_SEEDS` no longer lists Wave 1 names

## Implementation Notes

- Copy/port from referia `compare.py`, `pipeline.py`, `stores.py` as free functions
- Prefer JSON over PyYAML for stage-params value rendering

## Related

- CIP: 0002
- Cross-repo: lynguine CIP-001E Wave 1

## Progress Updates

### 2026-12-05

Task created on CIP-0002 Accept. Implementation started in worktree.

### 2026-12-05 (complete)

Wave 1 B names admitted; harness tests green.
