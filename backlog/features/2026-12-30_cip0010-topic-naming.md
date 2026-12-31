---
id: "2026-12-30_cip0010-topic-naming"
title: "CIP-0010: Admit subject_grain_name_focus_topic"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-30"
category: "features"
related_cips: ["0010"]
github_prs: [62]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip0010
- grain
- naming
---

# Task: CIP-0010 — admit topic naming

> Implements phase 1 of CIP-0010.

## Description

Pages that name topics call `subject_grain_name_focus_topic`, which only exists as a method
on referia's `Compute`. Move it into vongole and admit it.

## Acceptance Criteria

- [x] `subject_grain_name_focus_topic` is admitted at L1, with effect `external`
- [x] It returns the same as referia's version for the same state and replies
- [x] A failed call, or an empty or unusable reply, raises an error and changes no input
- [x] `label_model="stub"` makes no call
- [x] Names on the chart of a pending split are updated, and its geometry is not
- [x] Evidence and claims for functions already admitted stay valid
- [x] Ruff, ty and the full test suite pass

## Implementation Notes

- Put it in a new module. `topic_naming.py` and `figures.py` are imported by other grain
  functions, so editing them, or importing the LLM client there, would make evidence and
  claims for those functions stale.

## Related

- CIP: 0010, 0005 (propose, confirm and undo)

## Progress Updates

### 2026-12-30

Task created.

### 2026-12-30 (implementation)

Implemented in `vongole/functions/grain/naming.py`, on branch `cip0010-naming-and-stories`.

- 400 random states, with 370 stand-in LLM calls, give the same results and the same calls as
  referia's version.
- Existing evidence and claims are unchanged. The new function has no claims yet.
- On copies of three studies, Propose then Name works from the page, with a stand-in LLM. No
  live call has been made.
- Python 3.13 is left to CI.

### 2026-12-30 (completed)

Merged in PR 62, with CI passing on Python 3.12 and 3.13.
