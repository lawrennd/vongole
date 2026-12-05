---
id: "0003"
title: "vongole is a lynguine-dependent assessment package with an inheritable Compute"
status: "Ready"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-05"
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
- [ ] Documented editable install alongside local lynguine/referia worktrees stays accurate
- [ ] Family extras (`nlp`, `llm`, `distance`, `viz`) are selectable when seeds need them
- [ ] No dependency from lynguine core onto vongole

## Notes

Skeleton (`0.1.0a1`) satisfies the first two criteria. Extras remain empty until seed migration.

## References

- **Related Tenets**: `extend-lynguine-dont-fork`
- **External**: lynguine [REQ-0006](https://github.com/lawrennd/lynguine/blob/main/requirements/req0006_clear-architectural-boundaries.md), CIP-0007

## Progress Updates

### 2026-12-05

Requirement created (Ready). Package skeleton landed; extras and downstream inherit still open.
