---
id: "2026-12-29_cip000f-spacy-determinism"
title: "CIP-000F: Test the spaCy components for determinism"
status: "Proposed"
priority: "Medium"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["000F"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip000f
- claims
- determinism
- spacy
---

# Task: CIP-000F — Test the spaCy components for determinism

> Completes a gap left by CIP-000F phase 2 (HOW).

## Description

`sentence_split`, `named_entities` and `text_summarizer` have no `deterministic` claim,
because spaCy was not installed when they were checked and only their fallback code ran.
Test them with spaCy and its English model.

Installing spaCy is not enough. Without the model `en_core_web_sm`, the code quietly uses a
blank pipeline, and the check would record a pass that never used the model. The model's
version is not recorded with a claim either.

## Acceptance Criteria

- [ ] The determinism check refuses to record a pass for these components when spaCy or the
      model is missing, unless that is explicitly allowed
- [ ] A claim about them records the versions of spaCy and the model
- [ ] The examples include text in which the model finds a named person, so that
      `named_entities` returns something
- [ ] The three components are checked with both installed, in an environment separate from
      the project's own
- [ ] Any new claims are shown to Neil, and recorded only once approved

## Implementation Notes

- The model is a separate download, not a dependency of the `nlp` extra. Ask before
  downloading it, giving its source and size.
- Changing a seed's examples changes its stored evidence, which must be regenerated. It does
  not make existing claims stale.
- Independent of the other phase 3 tasks.

## Related

- CIP: 000F (phase 2)
- Code: `vongole/functions/nlp.py`, `vongole/claims/determinism.py`

## Progress Updates

### 2026-12-29

Task created.
