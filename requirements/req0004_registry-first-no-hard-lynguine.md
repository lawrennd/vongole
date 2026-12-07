---
id: "0004"
title: "vongole core is a registry-first package with no hard lynguine dependency"
status: "Validated"
priority: "High"
created: "2026-12-07"
last_updated: "2026-12-07"
related_tenets:
- verified-component-registry
stakeholders:
- Package consumers
- referia / DODS maintainers
- lynguine maintainers
tags:
- requirement
- packaging
- registry
- dependency-flip
---

# REQ-0004: vongole core is a registry-first package with no hard lynguine dependency

## Description

vongole’s **core** distribution installs Spec, Evidence, the admission
registry, seeds, and function bodies **without** requiring lynguine. The
engine that applies admitted components to lynguine stores is either:

- an optional `vongole[engine]` shim that still subclasses lynguine Compute, or
- (end state) lynguine’s own engine composing the vongole registry
  (lynguine CIP-0021).

**Why this matters**: Registered components are abstract operations. Processing
happens only when an engine applies them to data. The package graph should
match that ontology and eliminate the `vongole ↔ lynguine[assess]` cycle.

**Who benefits**: lynguine can depend on the registry; assess stacks stay
explicit; registry tests run without a store install.

## Acceptance Criteria

- [x] `pip`/`uv` can install vongole **without** installing lynguine
- [x] `import vongole.registry` / `register_component` succeeds without lynguine
- [x] Shadowing access names uses an access-namespace API (not constructing lynguine Compute)
- [x] `vongole.assess.compute.Compute` remains available when `[engine]` (or equivalent) is installed
- [x] Family extras (`nlp`, `llm`, `distance`, `viz`, `grain`) stay optional
- [x] lynguine CIP-0021 documents the flipped arrow for processing

## Notes

Supersedes the **dependency direction** in REQ-0003. REQ-0003’s inheritable
Compute shim remains valid as an interim compatibility surface until
composition lands.

## References

- vongole CIP-0007
- lynguine CIP-0021
- lynguine CIP-0007 / REQ-0006

## Progress Updates

### 2026-12-07

Requirement created (Ready). Implementation owned by CIP-0007.

### 2026-12-07 (Validated)

CIP-0007 closed: core installs without lynguine; access-namespace API in
place; `[engine]` shim retained; lynguine CIP-0021 Phase 2/3 composition and
referia CIP-0029 landed.
