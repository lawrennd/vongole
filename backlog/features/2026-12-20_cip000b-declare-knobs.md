---
id: "2026-12-20_cip000b-declare-knobs"
title: "CIP-000B: Declare page-fed scalar knobs in Spec.inputs"
status: "Ready"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["000B"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip000b-missing-default-wrapper"
tags:
- backlog
- features
- vongole
- cip000b
- seeds
- evidence
---

# Task: Declare page-fed knobs

> Implements step 4 of CIP-000B (HOW). Without this, the wrapper covers only the 26 already-declared scalar inputs.

## Description

For each component in CIP-000B's "Declaring the knobs pages pass" table:

1. Confirm against the dods page YAML that the knob is fed from a stored field or parameter (not only a literal `args` value). Drop rows that are literal-only.
2. Add the knob to `Spec.inputs` in `vongole/seeds.py` with its scalar type. Knobs whose default is `None` are declared with their scalar type.
3. Give `subject_grain_reset` a named `seed` default.
4. Bump `Spec.version` for each changed component.
5. Regenerate `vongole/evidence/seeds.json` with `VONGOLE_REVERIFY_L1=1`.

## Acceptance Criteria

- [ ] Each table row confirmed or dropped, with the page that feeds it noted in Progress Updates
- [ ] Knobs declared; L0 signature checks pass
- [ ] Changed components record the bumped `spec@<version>` in evidence
- [ ] For each declared knob, NaN through the emitted entry gives the default (test)
- [ ] `pytest tests/` passes

## Related

- CIP: 000B
- Audit: `2026-12-20_cip000b-audit-nan-handling`

## Progress Updates

### 2026-12-20

Task created after the audit showed 53 undeclared scalar knobs; scope chosen: declare the page-fed ones.
