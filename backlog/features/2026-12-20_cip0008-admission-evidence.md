---
id: "2026-12-20_cip0008-admission-evidence"
title: "CIP-0008: Admit phrase components with properties and L1 evidence"
status: "Ready"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["0008"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip0008-phrase-functions"
tags:
- backlog
- features
- vongole
- cip0008
- admission
- evidence
---

# Task: Admission and L1 evidence for CIP-0008 components

> Implements step 2 of CIP-0008 (HOW).

## Description

In `vongole/seeds.py`:

- Update the `llm_embed_extraction_phrases` `_admit` call: `inputs={"extraction_phrases": "sequence"}`, `outputs="sequence"`, `effect="external"`, new examples, and properties `list_result`, `length_preserved`, `embedding_on_text_items`, `keys_preserved`. The `_embed_l1` stub is unchanged.
- Admit `merge_phrase_lists` in a new `CIP0008_SEEDS` set: `inputs={"lists": "sequence"}`, `outputs="sequence"`, `effect="pure"`, properties `list_result`, `length_is_sum`, `order_preserved`.
- Regenerate `vongole/evidence/seeds.json` with `VONGOLE_REVERIFY_L1=1`.

## Acceptance Criteria

- [ ] Both names are admitted with L0 and stored L1 evidence
- [ ] Both resolve under `compute_profile="restricted"`
- [ ] `seeds.json` regenerated, with stale `llm_embed_extraction_phrases` evidence replaced
- [ ] `tests/test_seeds.py` evidence checks pass

## Implementation Notes

Run in the project environment (verify with `which python3` first). The regenerated evidence file changes only for the two affected entries; check the diff before committing.

## Related

- CIP: 0008
- REQ-0001 (admission), REQ-0002 (restricted profile)

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0008.
