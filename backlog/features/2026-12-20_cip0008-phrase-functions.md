---
id: "2026-12-20_cip0008-phrase-functions"
title: "CIP-0008: Implement phrase-list embed and merge functions"
status: "Completed"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["0008"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- features
- vongole
- cip0008
- phrases
- embed
---

# Task: Phrase-list embed and merge functions

> Implements step 1 of CIP-0008 (HOW). Admission, tests and release are separate tasks.

## Description

In `vongole/functions/phrases.py`:

- Add helpers `_as_phrase_items` (list, tuple, ndarray, missing values), `_phrase_text`, `_coerce_pca_dim`, `_pca_reduce` (numpy SVD, no sklearn) and `_l2_normalise` (with `eps` guard).
- Add `merge_phrase_lists(*lists, **named)`. It is pure, concatenates without reordering, copies items, and raises `ValueError` naming duplicate `phrase_id` values.
- Move `llm_embed_extraction_phrases` out of `llm.py` and redefine it to take phrase-dict lists and return new dicts with an L2-normalised `embedding`. Embed all non-blank phrases of a row in one `llm_embed` call. Default model becomes `text-embedding-3-large`.
- Keep a re-export in `llm.py` so `vongole.functions.llm.llm_embed_extraction_phrases` still imports.

## Acceptance Criteria

- [x] `merge_phrase_lists` implemented with ndarray/missing coercion and duplicate-ID error
- [x] `llm_embed_extraction_phrases` accepts list, tuple and ndarray; returns `[]` for None, NaN, empty or scalar string without calling the embedder
- [x] Output items are new dicts; inputs are not mutated; all other keys pass through
- [x] Blank-text items are returned unchanged and not sent to the embedder
- [x] `pca_dim` handles missing, NaN and `"null"` as no reduction; applies only when a row has more than one phrase
- [x] `l2_normalise` defaults to `True`
- [x] Re-export from `llm.py` works

## Implementation Notes

Port from `referia.assess.compute.embed` so the two agree, with one deliberate difference: referia's `_as_phrase_items` returns `[]` for an ndarray, and the vongole version must embed it, because pub-dialogue extracts come back from parquet as object arrays.

## Related

- CIP: 0008
- Reference: `referia/assess/compute/embed.py`, `vongole/functions/phrases.py`

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0008.

### 2026-12-20

Completed on branch `cip0008-phrase-embed` (commits f668bfa, fff02fb). `pytest tests/` passes (130 tests).
