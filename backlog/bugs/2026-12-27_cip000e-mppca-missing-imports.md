---
id: "2026-12-27_cip000e-mppca-missing-imports"
title: "CIP-000E: Two mppca functions raise NameError since the subpackage split"
status: "Completed"
priority: "High"
created: "2026-12-27"
last_updated: "2026-12-27"
category: "bugs"
related_cips: ["000E", "0005"]
github_prs: [50]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- bug
- vongole
- cip000e
- mppca
---

# Task: CIP-000E — restore two imports lost in the mppca split

> Implements part of CIP-000E phase 1 (HOW).

## Description

CIP-0005 Phase 1 (`3992eee`) split `grain/mppca` into a subpackage. Two names were
not imported in their new modules, so these functions raise `NameError`:

| Function | Missing name | Fails when |
|---|---|---|
| `diagnostics.example_phrases_for_soft_topics` | `hashlib` | any topic has an eligible phrase |
| `geometry.component_local_plane` | `weighted_leading_ppca` | the fitted component has fewer than `q_viz` directions, or there is no fit |

The existing tests do not reach either line.

## Acceptance Criteria

- [x] `example_phrases_for_soft_topics` returns ranked examples with a repeatable key
- [x] `component_local_plane` pads the plane when `component_fit` is `None`
- [x] Each function has a regression test that fails before the fix
- [x] The rest of the suite, including the goldens, passes unchanged

## Implementation Notes

- Only the imports change. `weighted_leading_ppca` lives in `ppca.py`, which
  `geometry.py` already imports from.
- Keep `vongole/evidence/seeds.json` out of the commit
  (`2026-12-21_seeds-json-date-churn`).

## Related

- CIP: 000E (phase 1), 0005 (phase 1)
- Backlog: `2026-12-27_cip000e-ruff-correctness-gate`

## Progress Updates

### 2026-12-27

Task created. Both failures reproduced by calling the functions.

### 2026-12-27 (implementation)

Both imports restored. Regression tests are in `tests/test_mppca_split_imports.py`;
both failed before the fix. The full suite passes (237 tests).
