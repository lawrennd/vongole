---
id: "2026-12-20_cip0009-admit-vq-walk-figure"
title: "CIP-0009: Admit vq_walk_figure"
status: "Completed"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["0009"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip0009-port-walk-builder"
tags:
- backlog
- features
- vongole
- cip0009
- admission
---

# Task: Admit `vq_walk_figure`

> Implements step 3 of CIP-0009 (HOW).

## Description

Add `vq_walk_figure(embeddings, cluster_ids, phrases=None, vq_mass=None, seed=0, vq_walk_speed=0.08, vq_walk_frames=48, vq_walk_subspace=8, vq_walk_linger=True)` and admit it in `vongole/seeds.py` with `effect="pure"`, typed inputs and `{"vq_spec": "str"}` output.

- Centres are recomputed as member means from `embeddings` and `cluster_ids`, not read from `codebook_embeddings` (those are L2-normalised and shift the centres).
- Empty inputs return `{"vq_spec": ""}`.
- Properties: frame count equals `vq_walk_frames`; one centre point per non-empty cell; empty inputs give `""`.
- Provide examples and regenerate `vongole/evidence/seeds.json` with `VONGOLE_REVERIFY_L1=1`.

## Acceptance Criteria

- [x] Admitted with L0 and stored L1 evidence; resolves under `compute_profile="restricted"`
- [x] Output deterministic for a given `seed`
- [x] Empty inputs give `""` without raising
- [x] `pytest tests/` passes, including `test_seeds.py`

## Related

- CIP: 0009
- REQ-0001, REQ-0002

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0009.

### 2026-12-20 (Completed)

Added `vq_walk_figure` in `vongole/functions/grain/vq.py` (re-exported via `vongole/functions/grain/__init__.py`) and admitted it in `vongole/seeds.py` with `effect="pure"`, typed scalar inputs (`seed`, `vq_walk_speed`, `vq_walk_frames`, `vq_walk_subspace`, `vq_walk_linger`), `outputs={"vq_spec": "str"}`, 3 examples (contiguous cells, non-contiguous cells with an empty cell gap, and empty unfitted inputs), and 3 L1 properties (`empty_inputs_give_blank`, `frame_count_matches`, `one_centre_per_nonempty_cell`). Regenerated `vongole/evidence/seeds.json` and added restricted/determinism/member-mean/NaN-knob tests in `tests/test_cip0009_vq_walk.py`.
