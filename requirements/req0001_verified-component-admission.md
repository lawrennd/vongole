---
id: "0001"
title: "YAML-callable assessment compute is admitted through a verified registry"
status: "Validated"
priority: "High"
created: "2026-12-05"
last_updated: "2026-12-05"
related_tenets:
- verified-component-registry
- tempered-verification
stakeholders:
- Assessment application authors (e.g. referia)
- DODS study composers
- lynguine maintainers
tags:
- requirement
- registry
- admission
- verification
---

# REQ-0001: YAML-callable assessment compute is admitted through a verified registry

## Description

Assessment functions that configurations may call by name are admitted into vongole only with an explicit registry entry: stable identity, declared spec (inputs, outputs, effect class), implementation reference, and evidence at a defined level. Unregistered names fail clearly. Specs remain stable while implementations and evidence can be replaced and tightened.

**Why this matters**: Aligns with verified-component-registry and tempered-verification — humans steer admission; automation authors bodies inside those structures.

**Who benefits**: Study authors who need a predictable callable surface; maintainers who need to raise assurance without renaming YAML.

## Acceptance Criteria

- [x] Every vongole YAML-callable assessment name has a registry entry with identity, spec, implementation, and evidence
- [x] Missing or non-admitted names raise actionable errors (no silent no-op)
- [x] Bound methods / context-receiving callables are not admitted; free functions with declared inputs are
- [x] Evidence can be raised (gate versions) without changing the callable name or breaking existing configs
- [x] Name collisions with lynguine access compute are rejected or explicitly aliased with a retirement path

## Notes

Cross-repo design detail lives in [lynguine CIP-0007](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007.md) and its verification note. This requirement states the vongole-facing outcome only.

Package-side Validated with CIP-0001 Close (first pure batch + admission API). Broader seed coverage and referia consumer confirmation remain lynguine CIP-0007 Phases 3–5 and do not reopen this package-side validation.

## References

- **Related Tenets**: `verified-component-registry`, `tempered-verification`
- **External**: lynguine CIP-0007, `cip/cip0007/verification.md`

## Progress Updates

### 2026-12-05

Requirement created (Ready). Package skeleton exists; admission API not yet implemented.

### 2026-12-05

Status → Implemented. `register_component` + first seed batch + restricted fail-closed resolution land in `0.1.0a2`.

### 2026-12-05

Status → Validated (package side). Gate: import + harness smoke, pytest 24 passed, VibeSafe structure validator clean. CIP-0001 Closed.
