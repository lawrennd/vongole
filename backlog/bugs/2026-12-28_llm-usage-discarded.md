---
id: "2026-12-28_llm-usage-discarded"
title: "LLM calls discard the token usage and model version the provider reports"
status: "Proposed"
priority: "High"
created: "2026-12-28"
last_updated: "2026-12-28"
category: "bugs"
related_cips: []
owner: "Neil Lawrence"
dependencies: []
tags:
- backlog
- llm
- cost
- provenance
---

# Task: Let a caller see the usage and model version of each LLM call

## Description

Each provider response says how many tokens were used and which model version answered.
`vongole/functions/llm.py` keeps neither:

- `_default_complete` returns only `resp.choices[0].message.content`
- `llm_embed` returns only the vectors

A caller cannot recover this afterwards, so the cost of past runs cannot be worked out from
what was saved.

It also makes provenance wrong downstream. When referia runs a pipeline, the registered
`llm_*` functions are vongole's and use vongole's own client. referia has a cost tracker and a
record of replies, but both belong to its own LLM manager, which these calls do not go through.

**Checked on 2026-12-28** with a fake client whose response reported 11 input tokens, 3 output
tokens and a model name. `llm_complete`, run through referia's compute, returned the text and no
reply details. The function that fills in referia's row records then gives:

| Field | Recorded | Should be |
|---|---|---|
| `reply_source` | `none`, as if no LLM was called | `new` |
| `model_version` | `unknown` | the model reported |
| Tokens | not recorded | 11 in, 3 out |

## Acceptance Criteria

- [ ] A caller can collect one record for each provider request made while a function runs
- [ ] Each record has the kind of call (completion or embedding), the model asked for, the model reported, and input and output tokens
- [ ] Anything the provider does not report is `None`, never zero or an estimate
- [ ] Every function that uses the default client is covered, including `llm_extract_phrases`, `llm_embed` and `llm_embed_extraction_phrases`
- [ ] A function that makes several requests gives one record for each
- [ ] Usage is still recorded when the request succeeds but the function then fails, for example because the reply cannot be parsed
- [ ] Calls on different threads do not get each other's records
- [ ] Records hold no prompt, reply text or key
- [ ] Return values, signatures and declared effects do not change, and nothing is collected unless a caller asks
- [ ] Tests use a fake client, with no network calls

## Implementation Notes

- referia's `collect_llm_replies` is a model for this: a context manager, backed by a
  `ContextVar`, that the caller opens around the call. Python does not pass context to worker
  threads by default, so it must be opened on the thread that makes the call. Document this.
- Record in `_default_complete` and around `_embeddings_create_with_retry`, the only two places
  that call the provider.
- An injected `complete=` or `embed=` returns only text or vectors, so vongole cannot know its
  usage. Provide a small public function that an injected callable can use to report its own.
- Keep the record's field names independent of the provider, so that
  `2026-12-23_provider-agnostic-llm-helpers` can fill them in for others.
- Prices do not belong here. They differ by model and change over time.

**After this**, separate tasks are needed in lynguine, to carry the records through
`ComputeOutcome`, and in referia, to save them in row and run records.

## Related

- `2026-12-23_provider-agnostic-llm-helpers`
- referia CIP-0030 defines `reply_source` and `model_version` in row records
- referia CIP-0038 (Proposed), "Recording usage"

## Progress Updates

### 2026-12-28

Found while revising referia CIP-0038.
