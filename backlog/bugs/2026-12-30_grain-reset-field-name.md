---
id: "2026-12-30_grain-reset-field-name"
title: "subject_grain_reset returns selected, but pages store selected_phrase"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-30"
category: "bugs"
related_cips: ["0011", "0003"]
github_prs: [63]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- bug
- vongole
- grain
---

# Task: Make Reset work from a page

## Description

The Reset button on study pages always fails:

> Multiple columns provided for return values of "subject_grain_reset" but Mapping/dataclass
> return is missing field(s) ['selected_phrase']

`subject_grain_reset` clears the phrase the reader had clicked, and returns it as `selected`.
Pages store the clicked phrase in `selected_phrase`, and ask Reset for that field. No study
page checked uses `selected`.

The error comes before anything is stored, so no saved work is lost.

referia's own copy also returns `selected`, and a test there expects it. Pages do not use that
copy, so it can wait until the copy is removed.

## Acceptance Criteria

- [x] `subject_grain_reset` returns `selected_phrase`, not `selected`
- [x] Its declared outputs match, and its version goes up
- [x] A test asks for every field a page's Reset button stores
- [x] Evidence is regenerated
- [x] On a copy of a study page, Reset runs and saves
- [x] Reset clears the clicked phrase

## Implementation Notes

- The change is in `vongole/functions/grain/fit.py` and `_reset_out` in `vongole/seeds.py`.
- Tried on a copy of a study by adding the field at run time: Reset then runs and saves.
- Changing the pages instead would also work, but every page would need it.
- `fit.py` is covered by the claims (CIP-000F) of seven functions, which go stale. CIP-0011
  makes the same ones stale, so merge the two together if CIP-0011 is accepted.
- Until CIP-0011 is done, a working Reset would save an empty chart, as Fit does now.

## Related

- CIP-0011

## Progress Updates

### 2026-12-30

Task created. Cause found and a fix tried on a copy. No code changed.

### 2026-12-30 (implementation)

Fixed on branch `cip0011-topic-charts`, together with the charts. On a copy of a study page,
Reset runs after a split is proposed, saves, and draws its chart. The clicked phrase is cleared
in a test that asks for the same fields as the page.

### 2026-12-30 (completed)

Merged in PR 63.
