---
id: "2027-01-02_cip0013-price-functions"
title: "CIP-0013: Admit the inference price study's functions"
status: "In Progress"
priority: "High"
created: "2027-01-02"
last_updated: "2027-01-02"
category: "features"
related_cips: ["0013"]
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

- [ ] The three functions are admitted, with examples and the properties in the CIP
- [ ] Admission refuses wrong versions of each
- [ ] The study gives the same numbers with vongole's versions, with its copies deleted
- [ ] No other component's evidence or claims become stale, apart from those in `series.py` and
      `charts.py`
- [ ] Ruff, ty and the full test suite pass

## Related

- CIP-0013
- `2027-01-02_cip0013-network-functions`, wave 3

## Progress Updates

### 2027-01-02

Task created.
