---
id: "2026-12-20_cip0009-pages-and-empty-store"
title: "CIP-0009: Update study pages and check the empty store"
status: "In Progress"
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

- [x] `03_cluster` loads on an empty store without error
- [x] After the fit, the walk figure is non-empty; save and reload preserve it
- [x] `03_vq.md` works with the split functions
- [ ] CIP-0009 marked Implemented, then Closed after validation

## Related

- CIP: 0009, 000B
- Repositories: dods-pub-dialogue, dods-ai-dialogue

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0009.

### 2026-12-21 (implemented, awaiting validation)

Smoke tests used a temporary copy of each study with real data, vongole 0.1.0a11 and the web app driven through `TestClient`.

`03_cluster` (dods-pub-dialogue, branch `cip0009-walk-figure`, no remote). The figure is built from `global_cluster_ids` (per-kind cells with disjoint ids). The fit button loses `vq_spec` and the walk knobs. A `vq_walk_figure` precompute draws the figure on load, and a new "Draw projection walk" button redraws it after a fit, because precomputes only run on load, reload and index change.
- empty store: loads (200), blank "No figure data" figure
- fit by kind (36,765 phrases, k=6), then draw: 48 frames, Play/Pause
- save, then a fresh app: figure derived from the saved store, 48 frames

`03_vq` (dods-ai-dialogue, PR mlatcl/dods-ai-dialogue#18). Fit and figure are separate buttons. The precompute now derives the walk from stored `cluster_ids`/`vq_mass`, and the page no longer fits on load, since without skip-if-stored a precompute fit would rerun k-means on every view.
- legacy stored `codebook.parquet`: 48 frames
- empty store: loads, blank figure
- fit, draw, save, fresh reload: 48 frames

Bug found by the smoke test, fixed upstream: lynguine's CIP-001F coercer rejected `numpy.bool_`, so a declared `bool` knob read from the data frame (`vq_walk_linger`) failed and `03_cluster` returned 503. CIP-000B's declared knobs switch that coercion on for them. Fix: lawrennd/lynguine#108. Until it is merged, pages need a lynguine main that contains it.

Remaining: validation by the owner, then close CIP-0009. Not yet tested: the NaN `n_vq` -> 64 and NaN `vq_walk_linger` -> `True` fallback at page level; both are covered by the vongole unit tests through the emitted entries.
