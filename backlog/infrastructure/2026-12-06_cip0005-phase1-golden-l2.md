---
id: "2026-12-06_cip0005-phase1-golden-l2"
title: "CIP-0005 Phase 1: golden tests + L2 core properties"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0005"]
owner: "lawrennd"
dependencies:
- "2026-12-06_cip0005-phase1-mppca-subpackage"
tags:
- backlog
- infrastructure
- vongole
- cip0005
- grain
- mppca
- evidence
---

# Task: CIP-0005 Phase 1 — golden tests + L2 core properties

## Description

Capture golden outputs from `main` (fixed embeddings + seed) for
`mppca_fit`, `fit_from_responsibilities`, `propose_split`, and the subject
grain seed/propose paths. After the subpackage split, assert equality. If
numerics drift, **stop** — do not fix forward.

Land the L2 property suite (row-stochastic R, monotone EM LL, seed
determinism, split mass conservation, M-step fixed point). Evidence
attachment (`mppca-core-properties` on admitted Layer-2 components) waits for
Phase 2; Phase 1 ships the pytest suite.

## Acceptance Criteria

- [x] Golden fixtures checked in (or generated once from pre-split `main` and frozen)
- [x] Post-split outputs match goldens bit-for-bit (or documented float tol)
      — CI: column-aligned ``allclose`` (KMeans label order / BLAS float noise)
- [x] L2 property tests cover the CIP-0005 Layer 1 list
- [x] Drift policy documented in test module docstring: stop, do not fix forward
- [x] Full pytest green

## Related

- CIP: 0005
- Depends on: `2026-12-06_cip0005-phase1-mppca-subpackage`
- Blocks: Phase 2 tasks

## Progress Updates

### 2026-12-06
Goldens in `tests/goldens/mppca_phase1.npz` (from pre-split `main`); suite in
`tests/test_cip0005_phase1_mppca.py`. Bit-for-bit match confirmed. L2 properties
landed; gate attachment deferred to Phase 2 evidence task.
