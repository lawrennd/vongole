---
id: "2026-12-05_cip0002-wave2-remaining-b-admission"
title: "CIP-0002 Wave 2: Admit remaining bucket-B free functions"
status: "Completed"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-05"
category: "features"
related_cips: ["0002"]
owner: "lawrennd"
dependencies:
- "2026-12-05_cip0002-wave1-thin-b-admission"
tags:
- backlog
- features
- vongole
- cip0002
- phase5
- admission
---

# Task: Wave 2 remaining B admissions

> lynguine CIP-001E Wave 2 bucket **B** names that need numpy / distance / llm extras.

## Description

Admit:

- `run_format_share_compare`
- `run_basis_share_compare`
- `run_document_distance_analysis` (populate `vongole[distance]` as needed)

Locked **out of B** (bucket **C** / referia Python only): reconstruction runners, subject-grain UX, `llm_classify_grounds` (study payload + prompt; revisit only with explicit general free-fn + `[llm]`).

## Acceptance Criteria

- [x] Each Wave 2 **B** name resolves under `compute_profile="restricted"`
- [x] Extras declared and install hints present where required
- [x] No referia import; bound-method refusal unchanged
- [x] CIP-0002 close checklist can tick Wave 2

## Implementation Notes

- Port soft-topic / bootstrap helpers with numpy (pinned in core deps)
- Distance façade in `vongole.functions.distance`; EMD via `vongole[distance]` (POT)

## Related

- CIP: 0002
- Cross-repo: lynguine CIP-001E Wave 2

## Progress Updates

### 2026-12-05

Task created on CIP-0002 Accept; Ready after Wave 1 lands.

### 2026-12-05 (complete)

Share-compare and distance façade admitted; `vongole[distance]` pins POT; full B harness green.
