---
id: "2026-12-27_cip000d-lock-liquid3"
title: "CIP-000D: Refresh the lock onto Liquid-3 lynguine and drop the Liquid 2 pin"
status: "Completed"
priority: "High"
created: "2026-12-27"
last_updated: "2026-12-27"
category: "infrastructure"
related_cips: ["000D"]
github_prs: [47, 48]
owner: "lawrennd"
dependencies:
- "2026-12-27_cip000d-python-floor"
tags:
- backlog
- infrastructure
- vongole
- cip000d
- python-liquid
- packaging
---

# Task: CIP-000D — lock refresh and Liquid pin

> Implements CIP-000D step 4 (HOW).

## Description

`uv.lock` currently pins lynguine git `main` at `76142b6` (2026-12-05) with
python-liquid 2.3.7. Lynguine `main` now requires Python `>=3.12` and
`python-liquid>=3,<4`. Refresh the lock onto that engine, confirm Liquid 3,
then drop `python-liquid>=2,<3` from the `[engine]` extra.

Do not publish a pin-free `[engine]` while the locked engine is still
Liquid 2. If the refresh fails tests, keep the pin and record the failure
on CIP-000D.

## Acceptance Criteria

- [x] `uv.lock` resolves lynguine `main` at a commit that requires `python-liquid>=3,<4`
- [x] Locked python-liquid is 3.x
- [x] `[engine]` no longer pins `python-liquid>=2,<3`
- [x] `from vongole import Compute` works with `--extra engine`
- [x] If the refresh cannot land, the Liquid 2 pin remains and CIP-000D records why

## Implementation Notes

- Run the refresh after the 3.12 floor task so the lock has one coherent
  resolver change set, or combine both lock edits in one commit if that
  stays reviewable.
- `[tool.uv.sources]` already points uv at lynguine git `main`.
- PyPI lynguine may still be 0.1.2. The pin drop is justified by the
  locked git engine, not by the current PyPI release.

## Related

- CIP: 000D
- Lynguine CIP-0022
- Depends on: `2026-12-27_cip000d-python-floor`

## Progress Updates

### 2026-12-27

Task created after CIP-000D acceptance.

### 2026-12-27 (implementation)

Lock refreshed to lynguine `c44a185` (`origin/main`) with python-liquid 3.0.0. `[engine]` pin dropped.

### 2026-12-27 (relock)

`origin/main` moved to lynguine `58859e01` (YAML dump of multiline strings with control characters). Lock refreshed onto that commit. python-liquid remains 3.0.0.
