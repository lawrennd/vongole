---
id: "2027-01-02_cip0013-productivity-functions"
title: "CIP-0013: Admit the productivity study's functions"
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

- [ ] The seven functions are admitted, with examples and the properties in the CIP
- [ ] Admission refuses a wrong version of each
- [ ] The study gives the same numbers with vongole's versions, with its copies deleted
- [ ] No other component's evidence or claims become stale, apart from those in `charts.py`
- [ ] Ruff, ty and the full test suite pass

## Related

- CIP-0013
- `2027-01-01_cip0013-pilot-functions`, wave 1
