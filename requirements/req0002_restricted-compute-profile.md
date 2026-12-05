---
id: "0002"
title: "Assessment compute can run under an explicit restricted profile"
status: "Ready"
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

- [ ] A restricted profile can be selected explicitly (no silent try-import fallback)
- [ ] Under restricted profile, only admitted vongole names (and documented lynguine access names) resolve
- [ ] Wrong-profile or unregistered names fail with errors that name the profile / extra
- [ ] Migration path exists from parallel unrestricted → restricted-available → restricted-sole (outcome sequence, not a specific calendar)
- [ ] Restricted harness can exercise admitted components without depending on referia

## Notes

Timing of “sole mode” is sequenced in lynguine CIP-0007 Phase 5. This requirement is the lasting outcome vongole must support.

## References

- **Related Tenets**: `verified-component-registry`, `extend-lynguine-dont-fork`
- **External**: lynguine CIP-0007 Phases 2d–5; backlog restricted-mode definition

## Progress Updates

### 2026-12-05

Requirement created (Ready). Harness and referia sole-mode not yet implemented.
