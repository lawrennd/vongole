---
id: "2026-12-30_cip0011-topic-charts"
title: "CIP-0011: Draw the topic charts in vongole"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-30"
category: "features"
related_cips: ["0011"]
github_prs: [63]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip0011
- grain
- figures
---

# Task: CIP-0011 — draw the topic charts in vongole

> Implements phases 1 to 3 of CIP-0011.

## Description

Under the restricted profile, Propose, Confirm, Undo and Fit save empty charts. Move referia's
four chart builders into vongole, and check that every chart has data.

## Acceptance Criteria

- [x] Each builder gives the same chart as referia's
- [x] No placeholder that returns an empty chart is left
- [x] An empty chart fails admission for the six functions that draw or return them
- [x] The VQ functions do not depend on the MPPCA code, nor the charts on an LLM client
- [x] On copies of study pages, every button leaves a chart for every topic
- [x] Ruff, ty and the full test suite pass

## Implementation Notes

- The builders are in `vongole/functions/grain/topic_figures.py`.
- `tests/goldens/topic_figures.json` was recorded from referia. The commit is in the file.
- Tried on copies of three studies. In one, saved fields were compared with those from before
  the change, for each button and fitting method: only the charts differ.
- Still to do under the CIP: referia re-exports the builders, and earlier CIPs are annotated.

## Related

- CIP-0011
- `2026-12-30_grain-reset-field-name`, fixed on the same branch

## Progress Updates

### 2026-12-30 (completed)

Merged in PR 63, with CI passing on Python 3.12 and 3.13.
