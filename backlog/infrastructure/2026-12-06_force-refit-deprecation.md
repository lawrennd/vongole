---
id: "2026-12-06_force-refit-deprecation"
title: "Deprecate ignored force_refit on grain/VQ Specs after one alpha"
status: "Proposed"
priority: "Low"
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
- force-refit
- deprecation
- cip001F
---

# Task: Deprecate ignored ``force_refit``

## Description

CIP-0005 / lynguine CIP-001F keep ``force_refit`` as an accepted unused
argument for one alpha (engine memoisation replaces skip-if-fit). After
that compatibility window, deprecate and remove from grain/VQ Specs and
adapters (vongole + referia consume).

## Acceptance Criteria

- [ ] One alpha release shipped with ignore-compat documented
- [ ] Deprecation warning (or Spec removal) in the following release
- [ ] Referia / demo callers stop passing ``force_refit`` where unused
- [ ] Tests updated

## Related

- CIP: 0005
- Upstream: lynguine CIP-001F

## Progress Updates

### 2026-12-06

Parked hook after CIP-0005 Close (compat window tracking).
