---
id: "2026-12-28_cip000f-claims-manifest"
title: "CIP-000F: Claim type and manifest"
status: "Completed"
priority: "High"
created: "2026-12-28"
last_updated: "2026-12-28"
category: "features"
related_cips: ["000F"]
github_prs: [57]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip000f
- claims
- manifest
---

# Task: CIP-000F — Claim type and manifest

> Implements CIP-000F phase 2 (HOW).

## Description

Add the claim type and a JSON manifest that holds claims about components. Each entry is
tied to a digest of the implementation and a digest of the spec, so a claim stops applying
when either changes.

## Acceptance Criteria

- [x] A claim has a name, basis, author, date and note. A `reviewed` claim also has a
      reviewer, who may be the author
- [x] Unknown bases, and `enforced`, are refused. So are claim names that are neither one
      of the initial three nor under a domain, such as `example.org/approved-for-exams`
- [x] The spec digest covers inputs, outputs, effect, argument modes, extra, version and
      property names. It does not cover property code
- [x] A claim whose implementation or spec digest does not match is reported as stale and
      treated as unknown
- [x] A stale or missing claim never stops `load_seeds()` or changes how a function runs
- [x] A malformed manifest is refused with a message that names the entry
- [x] The manifest records the package versions present when each claim was made
- [x] `vongole claims report` lists each component's claims, and those that are stale
- [x] `vongole claims reaffirm NAME...` renews stale claims only for the components named,
      and records who did so and when. No command renews all of them at once
- [x] The manifest is in the built wheel

## Implementation Notes

- New package `vongole/claims/`, with the manifest beside the code, as `seeds.json` is.
- Regenerating evidence must not touch claims. Evidence can be rerun by a machine; a claim
  is a person's statement about particular code.
- Use one canonical JSON form (sorted keys, UTF-8, fixed separators), since phase 4 will
  sign these bytes.
- A renewed `reviewed` claim needs a reviewer again. Without one it becomes `declared`.

## Related

- CIP: 000F (phase 2)
- Code: `vongole/evidence/digest.py`, `vongole/registry.py`, `vongole/__main__.py`


## Progress Updates

### 2026-12-28

Task created.

### 2026-12-28 (implementation)

Implemented in `vongole/claims/__init__.py`, with commands in `vongole/__main__.py`. The
manifest is `vongole/claims/manifest.json` and holds no claims yet.

- Digests are stored with each claim, not once per component. Otherwise a new claim would
  bring older, stale claims on the same component up to date.
- A renewal is a new claim by the person who renews it. The earlier one is in git history.
- A `tested` claim is renewed only if its check passes again.
- Repeated keys and unknown fields in the manifest are refused.
