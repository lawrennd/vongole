---
id: "2026-12-06_cip0005-close-and-followups"
title: "CIP-0005: Close on main, then consume / tidy / compress follow-ups"
status: "Completed"
priority: "High"
created: "2026-12-06"
last_updated: "2026-12-06"
category: "infrastructure"
related_cips: ["0005"]
owner: "lawrennd"
dependencies:
- "2026-12-06_cip0005-phase4-memo-coercion"
tags:
- backlog
- infrastructure
- vongole
- cip0005
- follow-up
- compression
---

# Task: CIP-0005 — Close, then follow-ups

> Sequenced plan after Phases 3–4 landed on `main` via
> [PR #22](https://github.com/lawrennd/vongole/pull/22).

## Plan (ordered)

### 1. Close CIP-0005 (vongole)

- [x] On `main`: mark CIP status **Implemented** → **Closed**
- [x] Checklist: Phases 1–4 done; note #22 merged; `compressed: false`
- [x] Sync REQ-0001 / 0002 / 0003 (already Validated — no change)
- [x] Commit + push CIP frontmatter

### 2. Referia consume (blocking for demos)

- [x] Fix `build_records.py` to use Mapping keys from `subject_grain_seed_fit`
- [x] Grain/VQ adapters + tests updated off positional unpacks
- [x] Smoke: seed → propose → confirm; synthetic bake with stub naming

### 3. Catalogue naming tidy

- [x] Fold helpers into `transitions/helpers.py`; thin `catalogue.py` shim
- [x] Tests green for CIP-0005 phase2/3

### 4. Compression (post-Close)

- [x] Decide: **batch-deferred** with recently closed 0001–0004 until
  `.vibesafe/documentation.yml` exists (`compressed: false` recorded on Close)
- [ ] When docs config exists: distill + set `compressed: true` (separate work)

### 5–6. Parked hooks

- [x] Backlog: `2026-12-06_named-outputs-distance-share` (raise CIP later)
- [x] Backlog: `2026-12-06_force-refit-deprecation` (after one alpha)

## Acceptance Criteria

- [x] CIP-0005 Closed on `main` with accurate notes
- [x] Referia seed bake no longer assumes tuple returns
- [x] Catalogue naming tidy Completed
- [x] Compression decided (batch-deferred with reason)
- [x] Optional distance/share CIP and `force_refit` deprecation tracked

## Related

- CIP: 0005
- PR: vongole #22 (Phases 3–4)
- Sibling: `2026-12-06_cip0005-catalogue-naming-tidy`
- Upstream: lynguine CIP-001F (Closed)

## Progress Updates

### 2026-12-06

Close + referia Mapping consume + naming tidy + parked hooks done.
Compression remains deferred to the batch / docs-config workstream.
