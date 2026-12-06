---
id: "2026-12-06_cip0005-close-and-followups"
title: "CIP-0005: Close on main, then consume / tidy / compress follow-ups"
status: "In Progress"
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
> [PR #22](https://github.com/lawrennd/vongole/pull/22). CIP-0005 status on
> `main` is still **In Progress**; this task owns Close and the work that
> remains *outside* that CIP.

## Plan (ordered)

### 1. Close CIP-0005 (vongole)

- [x] On `main`: mark CIP status **Implemented** → **Closed**
- [x] Checklist: Phases 1–4 done; note #22 merged; `compressed: false`
- [x] Sync REQ-0001 / 0002 / 0003 status if they should move toward Validated
  (already Validated — no change)
- [ ] Commit + push CIP (and requirement) frontmatter only

### 2. Referia consume (blocking for demos)

Direct callers still unpack grain returns as tuples.

- [ ] Fix `referia/examples/subject_grain_uq/build_records.py` to use
  Mapping keys from `subject_grain_seed_fit`
- [ ] Grep referia (and any other consumers) for positional unpack of
  `subject_grain_*` / `subject_vq_fit`; update or open issues
- [ ] Smoke: seed → propose path against vongole `main` / editable install

### 3. Catalogue naming tidy (Medium; Ready)

Existing task:
[`2026-12-06_cip0005-catalogue-naming-tidy`](2026-12-06_cip0005-catalogue-naming-tidy.md)

- [ ] Fold helpers into `transitions/` *or* rename so “catalogue” is one home
- [ ] Thin re-export shim if needed; tests green

### 4. Compression (post-Close)

CIP leaves `compressed: false`. `whats-next` already flags a **batch**
compression opportunity across recently closed vongole CIPs.

- [ ] Decide: compress CIP-0005 alone vs batch with 0001–0004
- [ ] If formal docs: add/use `.vibesafe/documentation.yml` (Sphinx/MyST targets)
- [ ] Distill engine-contract notes into package docs; set `compressed: true`

### 5. Optional later CIP (not this task)

Same named-output / Spec pattern for `distance.py` and `share_compare.py`
(CIP-0005 explicit non-goal). Raise a new CIP when ready.

### 6. Deferred cleanup (one alpha)

- [ ] Deprecate ignored `force_refit` on grain/VQ Specs after one alpha
  (CIP-0005 / CIP-001F compatibility window)

## Acceptance Criteria

- [ ] CIP-0005 Closed on `main` with accurate notes
- [ ] Referia seed bake no longer assumes tuple returns
- [ ] Catalogue naming tidy either Completed or explicitly re-prioritised
- [ ] Compression decided (done now, batched, or deferred with reason)
- [ ] Optional distance/share CIP and `force_refit` deprecation tracked
  (backlog or CIP), not lost in chat

## Related

- CIP: 0005
- PR: vongole #22 (Phases 3–4)
- Depends on: `2026-12-06_cip0005-phase4-memo-coercion`
- Sibling: `2026-12-06_cip0005-catalogue-naming-tidy`
- Upstream: lynguine CIP-001F (Closed)

## Progress Updates

### 2026-12-06

Plan written after #22 merge. CIP-0005 Closed on `main` (compression
deferred to batch). Continuing referia consume → naming tidy → parked hooks.
