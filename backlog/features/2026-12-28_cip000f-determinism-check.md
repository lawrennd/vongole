---
id: "2026-12-28_cip000f-determinism-check"
title: "CIP-000F: Test determinism claims by repeated runs"
status: "Completed"
priority: "Medium"
created: "2026-12-28"
last_updated: "2026-12-28"
category: "features"
related_cips: ["000F"]
github_prs: [57]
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

- [x] Each run is a new process with a different `PYTHONHASHSEED`
- [x] Outputs are compared exactly, including arrays, mappings and element order
- [x] A difference names the component and the example, and no `tested` claim is recorded
- [x] The claim records the check's name and version, the number of runs and the package
      versions
- [x] Components that need a stubbed model or a network service are not tested. A stub's
      output says nothing about the real service
- [x] A test component that depends on set order is caught
- [x] The whole check takes less than about a minute, by testing many components in each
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

### 2026-12-28 (implementation)

Implemented in `vongole/claims/determinism.py`. A full check takes about 20 seconds. The
three runs overlap, but start just over a second apart so that clock values differ.

- 47 of the 59 components pass and 12 are skipped. None differed.
- All `read-io` components are skipped as well as `external` ones, because their results
  depend on files that are not inputs. For example, the only example for
  `named_store_status` is a file that does not exist, so a pass would say nothing. This
  replaces the implementation note on components that write files.
- Stand-ins are recognised as callables among a seed's extra L1 arguments.
- An output of a type the check cannot compare exactly is a failure, not a pass.
