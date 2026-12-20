---
id: "2026-12-20_cip0009-pages-and-empty-store"
title: "CIP-0009: Update study pages and check the empty store"
status: "Proposed"
priority: "Medium"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["0009", "000B"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip0009-revise-subject-vq-fit"
- "2026-12-20_cip000b-release"
tags:
- backlog
- features
- vongole
- cip0009
- downstream
---

# Task: Pages and empty-store smoke test

> Implements steps 5 and 7 of CIP-0009 (HOW). Edits are in the study repositories, after a vongole release that contains CIP-000B and the revised fit.

## Description

- dods-pub-dialogue `03_cluster.md`: remove `vq_spec` and the `vq_walk_*` knobs from the fit button; add a `vq_walk_figure` precompute (using `field: [vq_spec]` list form so named `Mapping` output unpacks to the string column) and the `PlotlyFigure` entry back.
- dods-ai-dialogue `03_vq.md`: call the fit and the figure separately; it stores `vq_spec` today, so the stored form must keep working (the CIP recommends precompute and keeps `vq_spec` optional).
- Smoke test of `03_cluster`: loads with no codebook, shows an empty figure, fits, shows a non-empty walk, saves and reloads.
- Check a NaN `n_vq` gives `64` and a NaN `vq_walk_linger` gives `True`.

## Acceptance Criteria

- [ ] `03_cluster` loads on an empty store without error
- [ ] After the fit, the walk figure is non-empty; save and reload preserve it
- [ ] `03_vq.md` works with the split functions
- [ ] CIP-0009 marked Implemented, then Closed after validation

## Related

- CIP: 0009, 000B
- Repositories: dods-pub-dialogue, dods-ai-dialogue

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0009.
