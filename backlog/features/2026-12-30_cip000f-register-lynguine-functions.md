---
id: "2026-12-30_cip000f-register-lynguine-functions"
title: "Let lynguine register its own functions"
status: "Completed"
priority: "High"
created: "2026-12-30"
last_updated: "2026-12-31"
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

- [x] A function defined in the `lynguine` package can be registered under a name in the access namespace
- [x] A function from any other package is refused, and so is a lynguine function under a name that is not reserved
- [x] vongole's own import allowlist does not change, and nothing else can be admitted under a reserved name
- [x] Functions that take the engine, and bound methods, are still refused
- [x] The digest covers the lynguine modules that the function's module imports, directly or indirectly, and any data files named when it is registered
- [x] Changing one of those modules or files makes the function's claims stale
- [x] The caller can supply its own stored evidence and claims manifest
- [x] With out-of-date evidence, the function has no L1 evidence and fails a policy, but registering it does not raise
- [x] `check_components` checks a registered lynguine function like any other. One that is not registered still fails as `lynguine`
- [x] `admitted_compute_entries` does not return lynguine functions, so that lynguine does not list them twice
- [x] Existing digests, stored evidence and claims do not change
- [x] vongole still installs and imports without lynguine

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

Built on the branch `cip000F-signed-claims`, as `register_access_function` in `vongole/access.py`.

- A function that needs an argument its spec leaves out is refused. This catches one that takes
  the engine even if lynguine's list does not say so.
- Missing or malformed evidence is treated like out-of-date evidence. The reason is kept in
  `evidence_problem`, and lynguine decides whether to warn.
- vongole's engine uses specs to convert argument types. It leaves these functions out, so that
  registering them does not change how flows call them. lynguine's own `resolve_arg_types` needs
  the same change before it registers them.
- For an example that reads a file, the evidence holds the file's path but not its contents.
  Naming the file in `data_files` covers its contents.
- Tried on lynguine's ten functions: all but `today` have a digest, which covers between 4 and 21
  modules. `today` is not yet a function defined in lynguine.
- lynguine has since decided to retire `today` and register the other nine (its CIP-0044). This
  needs no change here. When lynguine removes it, take `today` out of
  `_DEFAULT_ACCESS_NAMESPACE`.

### 2026-12-31

Merged `main`, whose digests can now cover a study's own code. The two changes to
`vongole/evidence/digest.py` are combined, and no stored evidence changed. lynguine has merged
the run date (its PR 197), and its `render_liquid` registers through this route.
