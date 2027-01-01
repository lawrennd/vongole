---
id: "2027-01-01_compare-functions-refuse-arrays"
title: "Compare and distance functions fail on array columns"
status: "Proposed"
priority: "Low"
created: "2027-01-01"
last_updated: "2027-01-01"
category: "bugs"
related_cips: ["0002"]
github_prs: []
owner: "lawrennd"
dependencies: []
tags:
- backlog
- bugs
- vongole
- cip0002
---

# Task: Compare and distance functions fail on array columns

## Description

These raise `ValueError: The truth value of an array with more than one element is
ambiguous` when the named column is a numpy array, because they use `column or []` or
`if not column`:

| Function | Columns |
|---|---|
| `run_question_type_stress` | `contexts` |
| `run_wordlist_floor` | `quotes` |
| `run_basis_share_compare` | `bases`, `formats`, `doc_ids` |
| `run_format_share_compare` | `kinds` |
| `run_document_distance_analysis` | `doc_ids`, when `groups` has one entry per phrase |

Found while fixing `2027-01-01_reconstruction-refuses-arrays`. Nothing is known to depend
on it.

## Acceptance Criteria

- [ ] Each function gives the same result for a list and an array
- [ ] The annotations say that arrays are accepted

## Implementation Notes

- `_column` in `vongole/functions/verify.py` does this for the reconstruction functions.
- The fix changes source that evidence covers, so evidence needs regenerating and current
  claims about those components become stale.

## Related

- CIP: 0002

## Progress Updates

### 2027-01-01

Task created.
