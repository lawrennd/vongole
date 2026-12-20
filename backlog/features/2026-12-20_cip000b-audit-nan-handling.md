---
id: "2026-12-20_cip000b-audit-nan-handling"
title: "CIP-000B: Audit functions that handle NaN or None themselves"
status: "Completed"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["000B"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- features
- vongole
- cip000b
- audit
---

# Task: Audit NaN handling before adding the missing-value wrapper

> Implements step 1 of CIP-000B (HOW). The wrapper changes what the engine passes for missing values, so find what depends on the old behaviour first.

## Description

Scan `vongole/functions/` for admitted functions where a scalar `Spec.inputs` entry (`int`, `float`, `bool`) has a default and the body:

- checks NaN or `None` itself (`value != value`, `math.isnan`, `pd.isna`, `is None`), or
- converts the value without a guard (`int(x)`, `float(x)`), as `subject_vq_fit` does at `vq.py:100`.

Also list scalar-typed inputs that have **no** default, since the wrapper leaves those untouched.

## Acceptance Criteria

- [x] A table of affected functions in this task's Progress Updates: name, parameter, current handling, behaviour after the wrapper
- [x] Each function whose behaviour changes is marked "default is the intended meaning" or flagged for a decision
- [x] Unguarded conversions found are listed as the cases the wrapper fixes
- [x] No code changes in this task

## Related

- CIP: 000B

## Progress Updates

### 2026-12-20

Task created from accepted CIP-000B.

### 2026-12-20 — audit results

Method: enumerated the live registry (`load_seeds()`, 57 components). For each, compared `Spec.inputs` with `inspect.signature` and scanned the source for NaN/`None` checks and `int(...)`/`float(...)` conversions. Then grepped the dods study pages for which knobs they pass.

**Declared scalar inputs (what the wrapper as designed covers): 26.**

| Component | Parameter | Spec type | Default | Today with NaN | After wrapper |
|---|---|---|---|---|---|
| `subject_vq_fit` | `n_vq` | int | 64 | `int(NaN)` raises (the reported crash) | 64 |
| `subject_vq_fit` | `seed` | int | 0 | `int(NaN)` raises | 0 |
| `subject_vq_fit`, `subject_grain_fit`, `subject_grain_seed_fit` | `force_refit` | bool | False | NaN is truthy; ignored anyway | False |
| `subject_grain_fit` | `n_clusters` | int | 8 | `None` handled, NaN raises | 8 |
| `subject_grain_fit` | `seed` | int | 0 | raises | 0 |
| `subject_grain_seed_fit` | `k` | int | 1 | `None` handled, NaN raises | 1 |
| `subject_grain_seed_fit` | `seed` | int | 0 | raises | 0 |
| `subject_grain_propose_split` | `sigma2` | float | None | `None` handled, NaN passed to `float` | None, then module default |
| `subject_grain_propose_split` | `seed`, `n_children` | int | 0, 2 | raises | defaults |
| `augmentcurrency` | `sf` | int | 0 | raises | 0 |
| `text_summarizer` | `fraction` | number | 0.1 | NaN fraction used | 0.1 |
| `subject_grain_reset` | `seed` | int | only via `**kwargs` | — | **not covered**: no named default |
| `add`, `subtract`, `multiply`, `gte`, `lte`, `augmentcurrency.amount` | operands | number | none | NaN propagates (correct) | unchanged (required) |

No function treats NaN as a meaningful value of its own: the functions that guard check only `is None`, so NaN currently crashes or leaks through. The wrapper changes only those cases, to the default. No behaviour needs a decision.

**Findings that change CIP-000B's design:**

1. **Type names.** Specs use `number` (12 inputs) as well as `float` (1), `int` (10) and `bool` (3). The rule must treat `number` as a scalar type (lynguine's coercion also accepts `integer` and `boolean`). As written, the rule would skip `text_summarizer.fraction`.
2. **Coverage.** 53 scalar knobs with defaults are **not** declared in `Spec.inputs`, so the wrapper cannot see them. Many are converted unguarded (`int(...)`/`float(...)`), and the study pages pass most of them: `kmeans_n_init`, `kmeans_max_iter`, `em_accept` (grain, VQ); `vq_walk_*` (VQ); `min_words`, `max_words`, `max_items`, `quote_support_threshold` (`llm_extract_phrases`); `n_boot`, `min_gap`, `min_mass`, `n_perm`, `n_components` (compare, distance); `labelled_min_share` (turns); `n_folds` (reconstruction); `l2_normalise`, `pca_dim` (embed). A NaN in any of these still crashes after CIP-000B as written.
3. **`**kwargs` defaults.** `subject_grain_reset` declares `seed` but receives it through `**kwargs`, so there is no signature default to fall back to.

Status: audit complete. The design question raised by findings 1–3 goes back to CIP-000B before the wrapper task starts.
