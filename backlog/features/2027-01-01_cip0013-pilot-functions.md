---
id: "2027-01-01_cip0013-pilot-functions"
title: "CIP-0013: Admit the pilot study's functions"
status: "In Progress"
priority: "High"
created: "2027-01-01"
last_updated: "2027-01-01"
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

# Task: CIP-0013 — admit the pilot study's functions

> Implements wave 1 of CIP-0013.

## Description

The cultural map study has run with `mean_last_n`, `trilaterate_points` and `scatter_figure` as
candidates. Move them into vongole.

The pilot's `trilaterate_points` measures everything from the first reference point, so its
answer depends on the order of the points. On the study's data, starting from another country
moves a model by up to 0.96 from the best fit. Change it so that the order does not matter.

`weighted_mean` was planned for this wave, but the study did not need it. It moves to wave 2.

## Acceptance Criteria

- [ ] The three functions are admitted, with examples and the properties in the CIP
- [ ] `trilaterate_points` gives the same answer in any order, and matches the earlier code on
      exact distances
- [ ] `mean_last_n` matches the earlier code for every country in the study
- [ ] The study runs under the restricted profile for these functions, with its copies deleted
- [ ] No other component's evidence or claims become stale
- [ ] Ruff, ty and the full test suite pass

## Related

- CIP-0013
- `2027-01-01_spec-arg-modes-store-args`, found during the same study

## Progress Updates

### 2027-01-01

Task created.
