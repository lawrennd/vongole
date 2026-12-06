---
id: "2026-12-06_cip0004-l0-signature-check"
title: "CIP-0004: L0 Spec ↔ signature check on admission"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0004"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- infrastructure
- vongole
- cip0004
- admission
---

# Task: CIP-0004 — L0 signature check

## Description

On `register_component`, require `inspect.signature(implementation)` to cover every `Spec.inputs` key (allow `**kwargs`). Fail with a clear `AdmissionError` when the Spec and free function disagree.

## Acceptance Criteria

- [x] Spec input missing from signature → admission refused
- [x] `**kwargs` / VAR_KEYWORD satisfies undeclared Spec extras policy as documented
- [x] Unit tests cover pass and fail paths

## Related

- CIP: 0004

## Progress Updates

### 2026-12-06
Implemented `check_spec_signature` in `vongole/registry.py`; tests in `tests/test_cip0004_gates.py`.
