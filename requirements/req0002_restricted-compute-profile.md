---
id: "0002"
title: "Assessment compute can run under an explicit restricted profile"
status: "Validated"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-05"
related_tenets:
- verified-component-registry
- extend-lynguine-dont-fork
stakeholders:
- referia maintainers and reviewers
- DODS operators
tags:
- requirement
- restricted-mode
- profiles
---

# REQ-0002: Assessment compute can run under an explicit restricted profile

## Description

Consumers can select a restricted compute profile that only resolves names admitted to vongole’s registry (plus lynguine access compute where applicable). Unrestricted or application-local admission may exist during migration, but the restricted profile is first-class and eventually becomes the sole mode for assessment YAML callables in dependent apps.

**Why this matters**: Makes the verified registry enforceable in real workflows without forking lynguine’s engine.

**Who benefits**: Applications (referia) moving from a fat local registry to vongole; operators who want predictable, auditable callables.

## Acceptance Criteria

- [x] A restricted profile can be selected explicitly (no silent try-import fallback)
- [x] Under restricted profile, only admitted vongole names (and documented lynguine access names) resolve
- [x] Wrong-profile or unregistered names fail with errors that name the profile / extra
- [x] Migration path exists from parallel unrestricted → restricted-available → restricted-sole (outcome sequence, not a specific calendar)
- [x] Restricted harness can exercise admitted components without depending on referia

## Notes

Timing of “sole mode” is sequenced in lynguine CIP-0007 Phase 5. This requirement is the lasting outcome vongole must support.

Package-side Validated with CIP-0001 Close (`compute_profile="restricted"`, `vongole.harness`). Sole-mode flip remains lynguine CIP-0007 Phase 5 and does not reopen this validation.

## References

- **Related Tenets**: `verified-component-registry`, `extend-lynguine-dont-fork`
- **External**: lynguine CIP-0007, `restricted-referia.md`

## Progress Updates

### 2026-12-05

Requirement created (Ready).

### 2026-12-05

Status → Implemented. Restricted profile + harness + CI pytest coverage in `0.1.0a2`.

### 2026-12-05

Status → Validated (package side). Restricted smoke + `assert_rejects_unknown`; pytest harness suite green. CIP-0001 Closed.
