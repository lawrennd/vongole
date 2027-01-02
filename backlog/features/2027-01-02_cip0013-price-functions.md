---
id: "2027-01-02_cip0013-price-functions"
title: "CIP-0013: Admit the inference price study's functions"
status: "Completed"
priority: "High"
created: "2027-01-02"
last_updated: "2027-01-02"
category: "features"
related_cips: ["0013"]
github_prs: [78]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip0013
- numeric
- charts
---

# Task: CIP-0013 — admit the inference price study's functions

> Implements wave 4 of CIP-0013, the last.

## Description

The inference price study has run with three functions as candidates: `price_frontier`,
`log_linear_trend` and `step_series_figure`. Move them into vongole.

With them the study reproduces the trend in the original notebook, 15.9 times cheaper a year, and
the notebook's own list of price falls.

## Acceptance Criteria

- [x] The three functions are admitted, with examples and the properties in the CIP
- [x] Admission refuses wrong versions of each
- [x] The study gives the same numbers with vongole's versions, with its copies deleted
- [x] No other component's evidence or claims become stale, apart from those in `series.py` and
      `charts.py`
- [x] Ruff, ty and the full test suite pass

## Related

- CIP-0013
- `2027-01-02_cip0013-network-functions`, wave 3

## Progress Updates

### 2027-01-02 (completed)

- All 81 components load. Of the existing ones, only `mean_last_n`, `correlation_table`,
  `scatter_figure` and `grouped_bar_figure` have new evidence, because they share a file with the
  new functions.
- Admission refuses 21 wrong versions.
- The study gives the same values with vongole's versions. Four of its five stores are byte for
  byte the same. In the fifth, two fields of each trend have changed places. Its own copies are
  deleted.
- `step_series_figure` compared its end point as text in the study, which is wrong for numbers.
  This is corrected here.
- No claims are recorded yet. `check-determinism` passes for all three, but a claim needs a
  person to make it.

On the branch `cip0013-economic-functions`, PR 78.
