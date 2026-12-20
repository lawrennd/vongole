---
id: "2026-12-20_cip0009-revise-subject-vq-fit"
title: "CIP-0009: Revise subject_vq_fit to return codebook geometry only"
status: "Ready"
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

- [ ] Output keys exactly as above; `vq_spec` absent
- [ ] Walk knobs still accepted without error (the function takes `**_kwargs`)
- [ ] Existing VQ tests updated and passing; `test_seeds.py` passes after evidence regeneration
- [ ] Stored `vq_spec` columns in existing `codebook.parquet` files still load

## Related

- CIP: 0009
- Empty-store behaviour: CIP-000B

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0009.
