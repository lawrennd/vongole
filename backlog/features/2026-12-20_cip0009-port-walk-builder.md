---
id: "2026-12-20_cip0009-port-walk-builder"
title: "CIP-0009: Golden fixture and port of the projection-walk builder"
status: "Completed"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["0009"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- features
- vongole
- cip0009
- grain
- figures
---

# Task: Port `vq_projection_walk_plotly_spec` into vongole

> Implements steps 1 and 2 of CIP-0009 (HOW).

## Description

1. Record a golden fixture from referia's `vq_projection_walk_plotly_spec` (`referia/util/plotly_figures.py:1420`) on a small seeded matrix (for example 40 phrases, 4 cells, 8 frames). Store it under `tests/` as JSON.
2. Port the builder with its helpers (`_qr_stiefel`, `_ellipse_polyline`, `_plane_captured_variance`, `stiefel_step_scale`) into `vongole/functions/grain/figures.py`, replacing the stub at line 28. Replace `sklearn.decomposition.PCA` with a centred SVD, so the builder needs only numpy.

## Acceptance Criteria

- [x] Golden fixture committed, with the referia commit it was recorded from noted in the test
- [x] Ported builder matches the fixture, with coordinates equal up to the sign of each principal axis
- [x] The builder imports numpy only (no sklearn, no plotly)
- [x] The stub is gone

## Implementation Notes

The fixture must be recorded in the referia repository's environment; the test in vongole reads only the stored JSON. Compare structure exactly and coordinates with a sign-insensitive tolerance.

## Related

- CIP: 0009

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0009.

### 2026-12-20 (Completed)

Recorded `tests/goldens/vq_projection_walk.json` from `referia.util.plotly_figures.vq_projection_walk_plotly_spec` at referia commit `e0ef1274188771ceaaced3eeebd9da110406d167` (40 phrases × 10 dims, 4 unequal cells, 8 frames, `subspace=6`, `seed=7`). Ported `vq_projection_walk_plotly_spec` and its Stiefel/ellipse helpers into `vongole/functions/grain/figures.py` using centred `np.linalg.svd` with `Vt` row-sign canonicalisation (numpy-only, no sklearn/plotly/referia imports). Verified golden structural and coordinate parity in `tests/test_cip0009_vq_walk.py`.
