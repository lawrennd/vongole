---
id: "2026-12-20_cip0009-referia-reexports"
title: "CIP-0009: Referia re-exports the vongole VQ functions"
status: "Proposed"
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

- [ ] One implementation remains of each function
- [ ] `test_compute_vq.py` passes
- [ ] referia's pinned vongole version includes this CIP

## Related

- CIP: 0009
- Repository: referia

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0009. Proposed until a vongole release carries the revised fit and the figure.
