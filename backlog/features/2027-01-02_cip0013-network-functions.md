---
id: "2027-01-02_cip0013-network-functions"
title: "CIP-0013: Admit the economic fitness study's functions"
status: "Completed"
priority: "High"
created: "2027-01-02"
last_updated: "2027-01-02"
category: "features"
related_cips: ["0013"]
github_prs: [77]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip0013
- numeric
- networks
---

# Task: CIP-0013 — admit the economic fitness study's functions

> Implements wave 3 of CIP-0013.

## Description

The economic fitness study has run with seven functions as candidates:
`revealed_comparative_advantage`, `filter_bipartite_support`, `fitness_complexity`,
`economic_complexity_index`, `sinkhorn_scaling`, `bipartite_conductance` and
`correlation_table`. Move them into vongole.

The study used all seven. On its ten networks the scores match `fitkit`, with its corrected
ECI, and on R's test cases they match `economiccomplexity`.

## Acceptance Criteria

- [x] The seven functions are admitted, with examples and the properties in the CIP
- [x] Admission refuses a wrong version of each, including the earlier ECI from `fitkit`
- [x] The study gives the same numbers with vongole's versions, with its copies deleted
- [x] No other component's evidence or claims become stale, apart from those in `series.py`
- [x] Ruff, ty and the full test suite pass

## Related

- CIP-0013
- `2027-01-02_cip0013-productivity-functions`, wave 2

## Progress Updates

### 2027-01-02 (completed)

- All 78 components load. Only the evidence of `mean_last_n` changed, because it shares
  `series.py` with `correlation_table`.
- Admission refuses 22 wrong versions. Two are `fitkit`'s ECI from before its fix.
- The study's seven stores are byte for byte the same with vongole's versions. Its own copies are
  deleted.
- The sign of the ECI no longer depends on rounding when every row has the same number of links.
- No claims are recorded yet. `check-determinism` passes for all seven, but a claim needs a
  person to make it.

On the branch `cip0013-economic-functions`, PR 77.
