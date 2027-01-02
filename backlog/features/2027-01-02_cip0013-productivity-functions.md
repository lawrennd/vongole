---
id: "2027-01-02_cip0013-productivity-functions"
title: "CIP-0013: Admit the productivity study's functions"
status: "Completed"
priority: "High"
created: "2027-01-02"
last_updated: "2027-01-02"
category: "features"
related_cips: ["0013"]
github_prs: [76]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip0013
- numeric
- figures
---

# Task: CIP-0013 — admit the productivity study's functions

> Implements wave 2 of CIP-0013.

## Description

The productivity gap study has run with seven functions as candidates: `growth_rate`,
`weighted_mean`, `growth_contributions`, `residual_growth`, `chained_residual_growth`,
`shapley_growth_gap` and `grouped_bar_figure`. Move them into vongole.

`chained_residual_growth` was not in the CIP as accepted. Chained volumes do not add up, so the
answer from `residual_growth` depends on their reference year.

## Acceptance Criteria

- [x] The seven functions are admitted, with examples and the properties in the CIP
- [x] Admission refuses a wrong version of each
- [x] The study gives the same numbers with vongole's versions, with its copies deleted
- [x] No other component's evidence or claims become stale, apart from those in `charts.py`
- [x] Ruff, ty and the full test suite pass

## Related

- CIP-0013
- `2027-01-01_cip0013-pilot-functions`, wave 1

## Progress Updates

### 2027-01-02 (completed)

- All 71 components load. Only the evidence of `scatter_figure` changed, because it shares
  `charts.py` with the new builder.
- Admission refuses twelve wrong versions. One is a `chained_residual_growth` that subtracts
  volumes.
- The study's growth, attribution, gap and chart stores are byte for byte the same with vongole's
  versions. Its own copies are deleted.
- An infinite level is now treated like a missing one. The study has none.
- No claims are recorded yet. `check-determinism` passes for all seven, but a claim needs a
  person to make it.

On the branch `cip0013-economic-functions`, PR 76.
