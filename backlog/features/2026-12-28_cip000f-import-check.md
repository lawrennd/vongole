---
id: "2026-12-28_cip000f-import-check"
title: "CIP-000F: Flag components that may use generative AI"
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
tags:
- backlog
- vongole
- cip000f
- claims
- import-check
---

# Task: CIP-000F — Flag components that may use generative AI

> Implements CIP-000F phase 2 (HOW).

## Description

Flag a component that claims `no-generative-ai` when the modules in its digest import a
known LLM client. The flag prompts a reviewer. It is not a verdict.

Seven of the 59 components have a model generate text: `llm_chat`, `llm_classify`,
`llm_classify_grounds`, `llm_complete`, `llm_extract`, `llm_summarise` and
`llm_extract_phrases`. The check would flag eleven. The other four are `llm_embed`,
`llm_embed_extraction_phrases`, `merge_phrase_lists` and `segment_dialogue_units`.

## Acceptance Criteria

- [x] The check parses source and imports nothing, including imports inside functions
- [x] A flagged `no-generative-ai` claim is refused unless its basis is `reviewed` and its
      note explains why the flag does not apply
- [x] The message names the module and the import that caused the flag
- [x] A test fixes the flagged set at the eleven components above, so a change to it is
      noticed
- [x] The list of known clients is in one place and includes the main hosted and local ones
- [x] The documentation says what the check cannot see: plain HTTP calls, imports built at
      run time, callables passed in by the caller, and code in other packages

## Implementation Notes

- Reuse the source walk in `vongole/evidence/digest.py`.
- Moving the embedding or phrase helpers into their own modules would shorten the list of
  flags. That is a separate change, and not needed here.

## Related

- CIP: 000F (phase 2, "Import check")


## Progress Updates

### 2026-12-28

Task created.

### 2026-12-28 (implementation)

Implemented in `vongole/claims/import_check.py`. It flags the eleven components listed
above. A flagged claim is refused when made, and also if it is edited into the manifest by
hand. General cloud SDKs, such as `boto3`, are not on the list.
