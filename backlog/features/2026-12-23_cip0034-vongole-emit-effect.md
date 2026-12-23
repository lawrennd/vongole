---
id: "2026-12-23_cip0034-vongole-emit-effect"
title: "Emit Spec.effect on admitted and candidate registry entries"
status: "Completed"
priority: "High"
created: "2026-12-23"
last_updated: "2026-12-23"
category: "features"
related_cips: []
owner: "Neil D. Lawrence"
dependencies: []
tags:
- backlog
- registry
- effect
- concurrency
---

# Task: Emit `Spec.effect` on admitted and candidate registry entries

> Supports lynguine CIP-0034 (`plan` / `call` / `apply`) and referia CIP-002B
> (concurrent populate-all). Those CIPs live in other repositories.

## Description

`admitted_compute_entries` (`vongole/registry.py`) and
`candidate_compute_entries` (`vongole/candidates.py`) emit `name`, `function`,
`context`, `default_args` and `docstr`. The function's `effect` appears only
inside `docstr`. Lynguine needs it as a field so it can decide which entries
may run on a worker thread (`external` and `read-io` only).

## Acceptance Criteria

- [x] Both emitters add `"effect": <spec.effect>` to every entry.
- [x] Existing keys and their values are unchanged.
- [x] A test asserts every admitted seed and every registered candidate emits
      an `effect` from the allowed set (`pure`, `pure-seeded`,
      `state-passing`, `read-io`, `external`).
- [x] A test asserts `llm_extract_phrases`, `llm_embed` and
      `llm_embed_extraction_phrases` report the effect their seeds declare,
      so a change of effect is a visible, tested decision.
- [x] `poetry run pytest` passes.

## Implementation Notes

- Additive change; older lynguine ignores the key.
- Check what effect the LLM seeds declare today. If they are declared `pure`
  to satisfy property tests, decide in this task whether `external` is the
  honest declaration, because the lynguine rule will leave them serial
  otherwise. Record the answer in the task.
- **Decision (2026-12-23):** the LLM seeds already declare `external`, so no
  change of declaration was needed. The tests pin that value.

## Related

- Lynguine CIP-0034 *Pooling policy*
- Referia CIP-002B
- Sibling task: `2026-12-23_cip0034-vongole-shared-openai-client`

## Progress Updates

### 2026-12-23
Task created with Ready status.

### 2026-12-23
Completed. Both emitters add `effect`; `tests/test_cip0034_effect_on_entries.py`
covers admitted seeds, candidates for every effect class, unchanged keys and
the three LLM seeds. Full suite: 220 passed, 2 skipped.
