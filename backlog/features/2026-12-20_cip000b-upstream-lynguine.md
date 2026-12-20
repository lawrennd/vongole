---
id: "2026-12-20_cip000b-upstream-lynguine"
title: "CIP-000B: Propose missing-value omission upstream in lynguine"
status: "Proposed"
priority: "Low"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["000B"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip000b-release"
tags:
- backlog
- features
- vongole
- cip000b
- lynguine
---

# Task: Upstream proposal to lynguine

> Implements step 7 of CIP-000B (HOW). Optional; do after the wrapper is proven.

## Description

Write a short proposal for lynguine: an option on CIP-001F coercion (or a per-function Spec marker) that omits a missing value for a typed scalar input that has a default. Settle the open question in CIP-000B on which shape. If accepted and released, delete the vongole wrapper.

This is a lynguine CIP, not a vongole change.

## Acceptance Criteria

- [ ] Open question on the upstream shape answered in CIP-000B
- [ ] Proposal raised in lynguine (CIP or issue)
- [ ] If adopted: vongole wrapper removed and lynguine floor raised

## Related

- CIP: 000B
- lynguine CIP-001F

## Progress Updates

### 2026-12-20

Task created from accepted CIP-000B.
