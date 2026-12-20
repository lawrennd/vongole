---
id: "2026-12-20_cip000b-declare-knobs"
title: "CIP-000B: Declare page-fed scalar knobs in Spec.inputs"
status: "Completed"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["000B"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip000b-missing-default-wrapper"
tags:
- backlog
- features
- vongole
- cip000b
- seeds
- evidence
---

# Task: Declare page-fed knobs

> Implements step 4 of CIP-000B (HOW). Without this, the wrapper covers only the 26 already-declared scalar inputs.

## Description

For each component in CIP-000B's "Declaring the knobs pages pass" table:

1. Confirm against the dods page YAML that the knob is fed from a stored field or parameter (not only a literal `args` value). Drop rows that are literal-only.
2. Add the knob to `Spec.inputs` in `vongole/seeds.py` with its scalar type. Knobs whose default is `None` are declared with their scalar type.
3. Give `subject_grain_reset` a named `seed` default.
4. Bump `Spec.version` for each changed component.
5. Regenerate `vongole/evidence/seeds.json` with `VONGOLE_REVERIFY_L1=1`.

## Acceptance Criteria

- [x] Each table row confirmed or dropped, with the page that feeds it noted in Progress Updates
- [x] Knobs declared; L0 signature checks pass
- [x] Changed components record the bumped `spec@<version>` in evidence
- [x] For each declared knob, NaN through the emitted entry gives the default (test)
- [x] `pytest tests/` passes

## Related

- CIP: 000B
- Audit: `2026-12-20_cip000b-audit-nan-handling`

## Progress Updates

### 2026-12-20

Task created after the audit showed 53 undeclared scalar knobs; scope chosen: declare the page-fed ones.

### 2026-12-20 (Completed)

Parsed frontmatter YAML across `dods-pub-dialogue/*.md`, `dods-ai-dialogue/*.md` (including `dods-ai-dialogue-cip0001`), and `dods-research-mail/*.md` to separate `row_args` (stored fields) from literal `args`:

| Component | Declared scalar knobs (`Spec.version = "2"`) | Dropped / added vs draft | Feeding page(s) (`row_args`) |
|---|---|---|---|
| `subject_vq_fit` | `kmeans_n_init: int`, `kmeans_max_iter: int` | Confirmed (`vq_walk_*` deferred to CIP-0009 `vq_walk_figure`) | `dods-ai-dialogue/03_vq.md`, `dods-pub-dialogue/03_cluster.md` |
| `subject_grain_fit` | `sigma2: float`, `em_accept: int`, `kmeans_n_init: int`, `kmeans_max_iter: int` | Dropped `k` (`args: {k: 1}` literal only); added `sigma2` (`row_args`) | `dods-ai-dialogue/04_grain.md`, `dods-pub-dialogue/04_grain.md` |
| `subject_grain_seed_fit` | `sigma2: float`, `em_accept: int` | Confirmed | MPPCA seed counterpart of `04_grain.md` |
| `subject_grain_propose_split` | `em_accept: int` | Dropped `mass_threshold` (not passed on any page) | `dods-ai-dialogue/04_grain.md`, `dods-pub-dialogue/04_grain.md` |
| `subject_grain_undo_split` | `sigma2: float` | Added (audit of `04_grain.md` showed `row_args: {sigma2: sigma2}`, where `float(sigma2)` passed `NaN` into `topic_local_planes`) | `dods-ai-dialogue/04_grain.md`, `dods-pub-dialogue/04_grain.md` |
| `subject_grain_reset` | `n_clusters: int`, `sigma2: float`, `em_accept: int`, `seed: int`, `kmeans_n_init: int`, `kmeans_max_iter: int` | Added named defaults for `sigma2`, `em_accept`, `seed`, `kmeans_n_init`, `kmeans_max_iter` on `subject_grain_reset` so its direct Python call to `subject_grain_fit` does not forward NaNs | `dods-ai-dialogue/04_grain.md`, `dods-pub-dialogue/04_grain.md` |
| `llm_extract_phrases` | `min_words: int`, `max_words: int`, `max_items: int`, `quote_support_threshold: float` | Confirmed | `dods-ai-dialogue/02_extract.md`, `dods-pub-dialogue/02_extract.md`, `dods-research-mail/03_extract.md` |
| `llm_embed_extraction_phrases` | `l2_normalise: bool`, `pca_dim: int` | Confirmed | `dods-pub-dialogue/02_embed.md` (`l2_normalise`), `dods-ai-dialogue/02_embed.md` (`pca_dim`) |
| `run_format_share_compare` | `min_mass: float`, `n_boot: int`, `seed: int`, `min_gap: float` | Confirmed | `dods-ai-dialogue/06_compare.md` |
| `run_basis_share_compare` | `n_boot: int`, `seed: int`, `min_gap: float` | Dropped `min_mass` (not a parameter or `row_args` here) | `dods-ai-dialogue/07_part_b.md` |
| `run_document_distance_analysis` | `min_mass: float`, `n_perm: int`, `seed: int` | Dropped `n_components` (`args: {n_components: 2}` literal only) | `dods-ai-dialogue/05_distance.md` |
| `run_rebuild_speaker_turns` | `labelled_min_share: float`, `treat_speaker_1_as_facilitator: bool` | Added `treat_speaker_1_as_facilitator` (also fed via `row_args`) | `dods-ai-dialogue/01_turns.md` |
| `run_kind_reconstruction` | `n_folds: int`, `seed: int`, `ngram_min: int`, `ngram_max: int`, `min_df: int`, `max_features: int`, `C: float`, `verified_only: bool` | Expanded to all 8 scalar `row_args` knobs on `siding_kind.md` | `dods-ai-dialogue/siding_kind.md` |

Regenerated `vongole/evidence/seeds.json` (`spec@2` across all 13 updated components) and verified full test suite (`187 passed, 1 skipped` against PyPI `lynguine 0.1.2`; `188 passed` against local `lynguine` `main` with CIP-001F coercion).
