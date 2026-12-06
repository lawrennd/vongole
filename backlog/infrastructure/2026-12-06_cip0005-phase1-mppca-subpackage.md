---
id: "2026-12-06_cip0005-phase1-mppca-subpackage"
title: "CIP-0005 Phase 1: grain/mppca/ subpackage + MPPCAFit"
status: "Ready"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0005"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- infrastructure
- vongole
- cip0005
- grain
- mppca
---

# Task: CIP-0005 Phase 1 — mppca subpackage + MPPCAFit

## Description

Convert `vongole/functions/grain/mppca.py` into `grain/mppca/` (`ppca`, `em`,
`split`, `diagnostics`, `geometry`). Introduce frozen `PPCAComponent` /
`MPPCAFit`; core returns dataclasses (asdict shim at callers that still want
dicts). Strip `_coerce_*` from core signatures. Re-export current `__all__`
from `grain/mppca/__init__.py` so imports keep working. No YAML / admission
surface change. Stay in-tree (Accept decision).

## Acceptance Criteria

- [ ] `grain/mppca/` modules match CIP-0005 Layer 1 table; soft ~400-line guard
- [ ] `MPPCAFit` / `PPCAComponent` used by core fit paths; boundary shims only where needed
- [ ] Core signatures have no `_coerce_*` / YAML field swallowing
- [ ] `from vongole.functions.grain.mppca import …` (and prior attribute paths) still resolve
- [ ] Existing grain / CIP-0003 tests remain green before golden suite lands

## Related

- CIP: 0005
- Depends on: (none)
- Blocks: `2026-12-06_cip0005-phase1-golden-l2`
