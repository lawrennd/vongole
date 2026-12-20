---
id: "2026-12-20_cip0009-port-walk-builder"
title: "CIP-0009: Golden fixture and port of the projection-walk builder"
status: "Ready"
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

- [ ] Golden fixture committed, with the referia commit it was recorded from noted in the test
- [ ] Ported builder matches the fixture, with coordinates equal up to the sign of each principal axis
- [ ] The builder imports numpy only (no sklearn, no plotly)
- [ ] The stub is gone

## Implementation Notes

The fixture must be recorded in the referia repository's environment; the test in vongole reads only the stored JSON. Compare structure exactly and coordinates with a sign-insensitive tolerance.

## Related

- CIP: 0009

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0009.
