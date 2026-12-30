---
id: "2026-12-30_cip000f-register-lynguine-functions"
title: "Let lynguine register its own functions"
status: "Proposed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-30"
category: "features"
related_cips: ["000F"]
owner: "Neil Lawrence"
dependencies: []
tags:
- backlog
- compute
- policy
---

# Task: Let lynguine register its own functions

## Description

Give lynguine a way to register its own compute functions to the same standard as vongole's
components (CIP-000F, phase 5). They then have a spec, evidence and claims, and can meet a
policy.

## Acceptance Criteria

- [ ] A function defined in the `lynguine` package can be registered under a name in the access namespace
- [ ] A function from any other package is refused, and so is a lynguine function under a name that is not reserved
- [ ] vongole's own import allowlist does not change, and nothing else can be admitted under a reserved name
- [ ] Functions that take the engine, and bound methods, are still refused
- [ ] The digest covers the lynguine modules that the function's module imports, directly or indirectly, and any data files named when it is registered
- [ ] Changing one of those modules or files makes the function's claims stale
- [ ] The caller can supply its own stored evidence and claims manifest
- [ ] With out-of-date evidence, the function has no L1 evidence and fails a policy, but registering it does not raise
- [ ] `check_components` checks a registered lynguine function like any other. One that is not registered still fails as `lynguine`
- [ ] `admitted_compute_entries` does not return lynguine functions, so that lynguine does not list them twice
- [ ] Existing digests, stored evidence and claims do not change
- [ ] vongole still installs and imports without lynguine

## Implementation Notes

- `_module_path` and `_imported_modules` in `vongole/evidence/digest.py` only know about `vongole`.
- `attach_stored_l1` already takes stored evidence as an argument, but raises if it is out of date.
- Tests should use a small made-up package, so that they do not need lynguine.
- lynguine needs a vongole release with claims for its policy setting, and one with this change to register its functions. One release could do both.

## Related

- CIP: 000F
- [lynguine CIP-0044](https://github.com/lawrennd/lynguine/blob/main/cip/cip0044.md)

## Progress Updates

### 2026-12-30

Task created with Proposed status.
