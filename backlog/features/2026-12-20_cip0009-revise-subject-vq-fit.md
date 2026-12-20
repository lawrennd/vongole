---
id: "2026-12-20_cip0009-revise-subject-vq-fit"
title: "CIP-0009: Revise subject_vq_fit to return codebook geometry only"
status: "Completed"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["0009"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip0009-admit-vq-walk-figure"
tags:
- backlog
- features
- vongole
- cip0009
- vq
---

# Task: Revise `subject_vq_fit`

> Implements step 4 of CIP-0009 (HOW).

## Description

In `vongole/functions/grain/vq.py`:

- Remove the figure call (line 134 onward), the four `vq_walk_*` knobs and `vq_spec` from the output. The mapping becomes `cluster_ids, codebook_embeddings, codebook_phrases, vq_mass, n_vq, vq_inertia, vq_n_phrases`.
- Keep `force_refit` accepted and ignored, as now. Do not port referia's skip-if-fitted behaviour.
- Add no `_as_*` helpers. NaN knobs are handled by CIP-000B.
- Update `_vq_out`, `VQ_FIT_FIELDS`, evidence and tests.

## Acceptance Criteria

- [x] Output keys exactly as above; `vq_spec` absent
- [x] Walk knobs still accepted without error (the function takes `**_kwargs`)
- [x] Existing VQ tests updated and passing; `test_seeds.py` passes after evidence regeneration
- [x] Stored `vq_spec` columns in existing `codebook.parquet` files still load

## Related

- CIP: 0009
- Empty-store behaviour: CIP-000B

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0009.

### 2026-12-20 (Completed)

Removed `vq_projection_walk_plotly_spec` invocation, `vq_spec` output, `vq_walk_*` parameters, and ignored stored-field parameters from `subject_vq_fit` in `vongole/functions/grain/vq.py` (retaining `force_refit: bool = False` and `**_kwargs` so legacy callers passing walk knobs or stored fields do not error). Updated `VQ_FIT_FIELDS` and `_vq_out` to the 7-field geometry mapping, bumped `subject_vq_fit` `Spec.version` to `"3"`, regenerated `vongole/evidence/seeds.json`, updated `tests/test_cip0003_waves.py` and `tests/test_cip000b_missing_args.py`, and added full empty-store + legacy `vq_spec` column tests in `tests/test_cip0009_vq_walk.py`.
