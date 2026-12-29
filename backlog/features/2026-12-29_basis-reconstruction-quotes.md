---
id: "2026-12-29_basis-reconstruction-quotes"
title: "Let run_basis_reconstruction build its text from quotes and unit texts"
status: "Completed"
priority: "Medium"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["0006"]
github_prs: [61]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip0006
- reconstruction
---

# Task: Build the basis text from `text_source`

> Follows CIP-0006 (Closed), which admitted `run_basis_reconstruction`.

## Description

`run_basis_reconstruction` takes `text_source` (`phrase`, `quote`, `quote_and_phrase` or
`quote_and_unit`), but only uses it to label the report. The caller is expected to join
the text first with `siding_row_text`.

A referia configuration passes columns and cannot do that join. Its page therefore
analyses the phrases alone, while the report says "phrase plus quote". Nothing fails, so
the wrong figure is easy to miss.

## Acceptance Criteria

- [x] `quotes` and `unit_texts` can be passed, aligned with `phrases`, and the text is
      built from `text_source` with `siding_row_text`
- [x] Without them, results are the same as before
- [x] Columns of different lengths are refused
- [x] If one column is given and `text_source` needs the other, the call is refused
- [x] The inputs are declared in the Spec, its version is increased, and `seeds.json` is
      regenerated
- [x] Ruff, ty and the full test suite pass

## Implementation Notes

- Refuse with an exception, not an empty result, so that a page does not replace saved
  results with nothing.
- With neither column, the function cannot tell joined text from bare phrases, so a
  configuration that passes only `phrases` still gets a wrong label.
- Evidence covers whole modules, so changing `verify.py` also makes the claims for the
  other functions in it stale (CIP-000F). Renewing a claim is for its author, after
  reading the change. It is not part of this task.

## Related

- CIP: 0006, 000B (declared inputs), 000F (claims)
- Code: `vongole/functions/verify.py`, `vongole/seeds.py`

## Progress Updates

### 2026-12-29

Task created.

### 2026-12-29 (implementation)

Implemented on branch `basis-reconstruction-text`. All 517 tests pass on Python 3.12, with
Ruff and ty clean. Python 3.13 is left to CI.

- A referia page that passes the columns gives the same figures as joining the text first.
- `seeds.json` was regenerated in full. Records in which only the date differed were put
  back, so four change: the three reconstructions and `ppca_coverage_walk`, which imports
  from `verify.py`.
- The 12 claims for those four functions are now stale and have not been renewed.

### 2026-12-29 (merged)

PR 61 is merged. CI passes on Python 3.12 and 3.13. The 12 stale claims are still to be
renewed by their author.
