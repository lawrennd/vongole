---
author: "Neil D. Lawrence"
created: "2026-12-21"
id: "000C"
last_updated: "2026-12-21"
status: "Implemented"
compressed: false
related_requirements: ["0001", "0002"]
related_cips: ["0005", "0009", "000A"]
tags:
- cip
- grain
- mppca
- figures
- admission
title: "Admit ppca_coverage_walk: the MPPCA component coverage walk, ported from referia"
---

# CIP-000C: Admit `ppca_coverage_walk`: the MPPCA component coverage walk, ported from referia

## Status

- [x] Proposed - Initial idea documented
- [x] Accepted - Approved, ready to start work
- [x] In Progress - Actively being implemented
- [x] Implemented - Work complete, awaiting verification
- [ ] Closed - Verified and complete
- [ ] Rejected - Will not be implemented
- [ ] Deferred - Postponed

Accepted on 2026-12-21, when the maintainer chose to port the function to
vongole rather than repair it in referia. The pull request is the review
gate for Implemented → Closed.

## Summary

Admit `ppca_coverage_walk` as a pure grain function in
`vongole/functions/grain/ppca_walk.py`. It animates a Brownian walk through
random 2-D planes of the codebook and reports, for each lens, how much of its
own cells its fitted 95% PPCA ellipse covers. It is the lens-mixture
counterpart of `vq_walk_figure` (CIP-0009).

## Motivation

The function was written in referia (`feature/ppca-coverage-walk`, commit
`636e95b`) before the grain code moved to vongole. After CIP-0005 and CIP-0009
it no longer imports on referia `main`: it needs the coercion helpers
(`_as_bool`, `_as_float`, `_as_int`, `_spec_for_store`) that the referia
`vq` module dropped when it became a re-export of vongole.

The function is built only from pieces vongole already owns: the PPCA fit
(`mppca.fit_weighted_ppca`), the walk helpers in `figures.py`
(`stiefel_step_scale`, `_ellipse_polyline`, the palette), and the phrase
helpers. Keeping it in referia would duplicate the helpers and add
review-domain code that Phase 5 is moving out. The `figures.py` header says
MPPCA figure specs "stay in referia unless promoted by their own CIP"; this
is that CIP.

## Detailed Description

`ppca_coverage_walk(codebook_embeddings, responsibilities, codebook_phrases,
topic_keys, topic_labels, sigma2, vq_walk_speed, vq_walk_frames,
vq_walk_subspace, vq_walk_linger, seed)` returns the named outputs

| Output | Type | Content |
|---|---|---|
| `ppca_walk_spec` | str | Plotly spec as JSON (cells, component centres, 95% ellipses, uncovered cells), one frame per plane |
| `ppca_coverage_md` | str | Per-lens table (cells, PPCA factors, variance in the factors, own-ellipse coverage min / mean / max over planes) and a saturation warning |
| `ppca_coverage_mean` | float | Mean over frames of the share of cells inside their own lens's ellipse |

Design points:

- **Read-only.** Components are re-fitted from the current responsibilities
  with one weighted-PPCA step at fixed shared σ². Nothing is written to the
  grain store, so the effect is `pure`.
- **Named outputs.** Referia's version returned a positional tuple. The
  vongole version returns a mapping, as CIP-0005 Phase 3 requires, so a page
  binds outputs by name.
- **Unfitted pages.** Missing or empty codebook or responsibilities give
  blank outputs (`""`, `""`, NaN), as `vq_walk_figure` does, so a page renders
  before the first fit. Present but incompatible shapes raise `ValueError`.
- **Saturation.** When a lens keeps q ≥ cells − 1 factors its ellipse spans its
  own cells exactly, so high coverage is nearly guaranteed. The markdown flags
  this instead of letting it read as evidence.
- **Imports.** `figures.py` stays numpy-only. `ppca_walk.py` imports it
  lazily, because `figures` imports `vongole.candidates`, which imports the
  seeds.

## Implementation Plan

1. Port `ppca_walk.py` into `vongole/functions/grain/`, importing the vongole
   helpers.
2. Export it from `vongole.functions.grain` and admit it in `seeds.py` with
   typed inputs, three examples and three properties.
3. Regenerate the stored L1 evidence for the new component only.
4. In referia, re-export the function and register it on `04_grain` after the
   next vongole release (separate change, in the referia repository).

## Backward Compatibility

Additive. No existing component changes. Referia's unmerged branch is
superseded once step 4 lands.

## Testing Strategy

`tests/test_cip000c_ppca_walk.py`: the three referia tests (shapes and
coverage text, tight components cover well, mismatched `R` raises), lens
labels, blank outputs for unfitted inputs, and admission (restricted
resolution, determinism, list and ndarray inputs agree, L1 evidence present).

## Related Requirements

- REQ-0001, REQ-0002

## Implementation Status

- [x] Port module into `vongole/functions/grain/ppca_walk.py`
- [x] Admit in `vongole/seeds.py`; export from `vongole.functions.grain`
- [x] Stored L1 evidence for `ppca_coverage_walk`
- [x] Tests
- [ ] Referia re-export and `04_grain` registration (after the next vongole release)

## References

- referia branch `feature/ppca-coverage-walk` (commit `636e95b`)
- CIP-0005 (MPPCA decomposition, named outputs), CIP-0009 (VQ walk), CIP-000A (candidates)
