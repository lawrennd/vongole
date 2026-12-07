---
id: "0003"
title: "vongole is a lynguine-dependent assessment package with an inheritable Compute"
status: "Validated"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-07"
related_tenets:
- extend-lynguine-dont-fork
stakeholders:
- Package consumers
- referia / DODS maintainers
tags:
- requirement
- packaging
- inheritance
- doa
---

# REQ-0003: vongole is a lynguine-dependent assessment package with an inheritable Compute

## Description

vongole installs as its own distribution that depends on lynguine. It exposes a `Compute` type that extends lynguine’s assessment compute engine. lynguine remains usable without vongole. Optional family extras group heavy dependencies without forcing them on access-only installs.

**Why this matters**: Implements clear architectural boundaries (see also lynguine REQ-0006) from the vongole side of the dependency arrow.

**Who benefits**: Apps that need assessment compute; users who only need lynguine access.

## Acceptance Criteria

- [x] `pip`/`uv` can install vongole with a declared lynguine dependency
- [x] `vongole.Compute` subclasses `lynguine.assess.compute.Compute`
- [x] Documented editable install alongside local lynguine/referia worktrees stays accurate
- [x] Family extras (`nlp`, `llm`, `distance`, `viz`) are selectable when seeds need them
- [x] No dependency from lynguine core onto vongole

## Notes

Package-side Validated with CIP-0001 Close (`0.1.0a2`). Extras remain declared but empty until deferred seeds require them (selectable today; populated later).

**2026-12-07**: Dependency **direction** superseded by [REQ-0004](req0004_registry-first-no-hard-lynguine.md) / CIP-0007. The inheritable `Compute` shim remains an interim compatibility surface (`vongole[engine]`) until lynguine CIP-0021 composition replaces subclassing. Do not treat “vongole hard-depends on lynguine” as a lasting acceptance criterion.

## References

- **Related Tenets**: `extend-lynguine-dont-fork`
- **External**: lynguine REQ-0006, CIP-0007

## Progress Updates

### 2026-12-05

Requirement created (Ready). Skeleton (`0.1.0a1`) satisfied the first two criteria.

### 2026-12-05

Status → Implemented. README editable-install docs refreshed; extras remain empty placeholders for deferred seeds.

### 2026-12-05

Status → Validated (package side). Install/subclass/smoke verified under `uv`; CIP-0001 Closed.
