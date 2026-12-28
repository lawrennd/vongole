---
id: "2026-12-28_cip000f-determinism-check"
title: "CIP-000F: Test determinism claims by repeated runs"
status: "Proposed"
priority: "Medium"
created: "2026-12-28"
last_updated: "2026-12-28"
category: "features"
related_cips: ["000F"]
owner: "lawrennd"
dependencies:
- "2026-12-28_cip000f-claims-manifest"
tags:
- backlog
- vongole
- cip000f
- claims
- determinism
---

# Task: CIP-000F — Test determinism claims by repeated runs

> Implements CIP-000F phase 2 (HOW).

## Description

Give the `deterministic` claim a `tested` basis. Run a component's examples more than once,
in separate processes, and compare the outputs.

A pass means that no difference was found, not that none is possible. The claim must say so.

## Acceptance Criteria

- [ ] Each run is a new process with a different `PYTHONHASHSEED`
- [ ] Outputs are compared exactly, including arrays, mappings and element order
- [ ] A difference names the component and the example, and no `tested` claim is recorded
- [ ] The claim records the check's name and version, the number of runs and the package
      versions
- [ ] Components that need a stubbed model or a network service are not tested. A stub's
      output says nothing about the real service
- [ ] A test component that depends on set order is caught
- [ ] The whole check takes less than about a minute, by testing many components in each
      process

## Implementation Notes

- Some components behave differently when an optional package is missing. Examples are
  `histogram` (matplotlib) and `text_summarizer` (spaCy). Record which were present.
- Components that write files or read the clock need care: compare what they return, and
  give each run its own directory.

## Related

- CIP: 000F (phase 2)
- Code: `vongole/seeds.py` (examples), `vongole/registry.py`


## Progress Updates

### 2026-12-28

Task created.
