---
id: "2026-12-28_cip000f-first-claims"
title: "CIP-000F: First claims for the seed components"
status: "Completed"
priority: "Medium"
created: "2026-12-28"
last_updated: "2026-12-28"
category: "features"
related_cips: ["000F"]
github_prs: [57]
owner: "lawrennd"
dependencies:
- "2026-12-28_cip000f-claims-manifest"
- "2026-12-28_cip000f-import-check"
- "2026-12-28_cip000f-determinism-check"
tags:
- backlog
- vongole
- cip000f
- claims
- seeds
---

# Task: CIP-000F — First claims for the seed components

> Implements CIP-000F phase 2 (HOW).

## Description

Draft claims for the 59 seed components, have Neil check the list, then record it.

A claim names the person who makes it, so nothing is recorded in a person's name until they
have agreed to it.

## Acceptance Criteria

- [x] Every component has been considered for all three claims. Where one is not made, the
      draft says why
- [x] The seven components that generate text do not claim `no-generative-ai`
- [x] `llm_embed` and `llm_embed_extraction_phrases` claim neither `local-only` nor
      `deterministic`. Where the text goes depends on `OPENAI_BASE_URL`
- [x] Components that call lynguine say in their notes that the digest does not cover that
      code
- [x] The four flagged components that generate nothing claim `no-generative-ai` only if a
      person has reviewed them
- [x] `tested` claims come from the determinism check, not from hand editing
- [x] Neil has approved the list before it is committed
- [x] The README explains how to read and renew claims

## Implementation Notes

- Expected `no-generative-ai`: 52 of 59, being all but the seven that generate text. Of
  these, 48 can be `declared` and four need review.
- `text_summarizer` selects existing sentences, so it is not generative.
- Two components call lynguine: `segment_dialogue_units` (`document_segment`) and
  `named_store_status` (`store_stat`).
- `segment_dialogue_units` and the `llm_*` functions accept callables from the caller. A
  claim describes the default behaviour, not what is passed in.

## Related

- CIP: 000F (phase 2)


## Progress Updates

### 2026-12-28

Task created.

### 2026-12-28 (claims recorded)

Neil approved the list, and the manifest matches it: 146 claims on 52 components.

| Claim | Basis | Components |
|---|---|---|
| `no-generative-ai` | declared | 48 |
| `no-generative-ai` | reviewed | 4 |
| `local-only` | declared | 50 |
| `deterministic` | tested | 44 |

- The seven components that generate text have no claims.
- `sentence_split`, `named_entities` and `text_summarizer` have no `deterministic` claim.
  They passed, but without spaCy, so only their fallback code ran. They need testing with
  spaCy and its English model.
- `run_document_distance_analysis` was tested with POT installed.
- The check now names imported packages that are missing. It does not record such a pass
  unless `--allow-missing` names the package. `merge_phrase_lists` was recorded this way,
  because it does not use `openai` or `dotenv`.
