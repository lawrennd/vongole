---
id: "2026-12-20_cip0009-referia-reexports"
title: "CIP-0009: Referia re-exports the vongole VQ functions"
status: "Completed"
priority: "Medium"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["0009"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip0009-revise-subject-vq-fit"
tags:
- backlog
- features
- vongole
- cip0009
- referia
---

# Task: Referia re-exports (outside vongole)

> Implements step 6 of CIP-0009 (HOW). The change is in the referia repository, after a vongole release containing the earlier tasks.

## Description

In referia, make `referia.assess.compute.vq.subject_vq_fit` and `referia.util.plotly_figures.vq_projection_walk_plotly_spec` re-export the vongole versions. Delete the duplicates and their `_as_*` helpers. `PlotlyFigure` rendering is unchanged.

## Acceptance Criteria

- [x] One implementation remains of each function
- [x] `test_compute_vq.py` passes
- [x] referia's pinned vongole version includes this CIP

## Related

- CIP: 0009
- Repository: referia

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0009. Proposed until a vongole release carries the revised fit and the figure.

### 2026-12-20 (implemented, in review)

Referia PR https://github.com/lawrennd/referia/pull/107 (branch `cip0009-vq-reexports`). `referia.assess.compute.vq` and `referia.util.plotly_figures` re-export the vongole objects; about 700 duplicate lines removed; `pyproject.toml` requires `vongole>=0.1.0a11` and `uv.lock` pins the release merge commit. Full referia suite against 0.1.0a11: 1299 passed, 1 skipped, 19 xfailed, 3 xpassed. Set to Completed when the PR merges.

Behaviour change the pages must absorb: `subject_vq_fit` no longer returns `vq_spec`, skips on stored values, or takes `vq_walk_*` knobs. The figure comes from `vq_walk_figure` (next task, `2026-12-20_cip0009-pages-and-empty-store`).

### 2026-12-21

Referia PR #107 merged. Completed.
