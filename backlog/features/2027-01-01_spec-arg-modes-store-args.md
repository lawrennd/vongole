---
id: "2027-01-01_spec-arg-modes-store-args"
title: "Let a Spec say that a function takes store_args"
status: "Proposed"
priority: "Low"
created: "2027-01-01"
last_updated: "2027-01-01"
category: "features"
related_cips: ["000A"]
owner: "Neil Lawrence"
dependencies: []
tags:
- backlog
- registry
- spec
---

# Task: Let a Spec say that a function takes store_args

## Description

lynguine can pass a function a column from another store through `store_args` (lynguine
CIP-0031). `ARG_MODES` in `vongole/registry.py` does not list it, so a Spec that names it is
refused with "Unknown arg_modes". In a study, one such candidate stops all of them from loading,
and the dry run then reports every function as "effect unknown".

The modes are descriptive, so a function that leaves `store_args` out still receives its data.
The Spec is then incomplete.

## Acceptance Criteria

- [ ] A Spec can list `store_args` in `arg_modes`
- [ ] A test covers it, for an admitted component and for a candidate
- [ ] No existing Spec changes, so that no evidence or claim becomes stale

## Related

- CIP: 000A

## Progress Updates

### 2027-01-01

Found while building the first study for CIP-0013. Task created.
