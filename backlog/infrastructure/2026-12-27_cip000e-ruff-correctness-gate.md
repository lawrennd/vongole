---
id: "2026-12-27_cip000e-ruff-correctness-gate"
title: "CIP-000E: Add Ruff with a correctness-only gate in CI"
status: "Ready"
priority: "High"
created: "2026-12-27"
last_updated: "2026-12-27"
category: "infrastructure"
related_cips: ["000E"]
owner: "lawrennd"
dependencies:
- "2026-12-27_cip000e-mppca-missing-imports"
tags:
- backlog
- infrastructure
- vongole
- cip000e
- lint
- ruff
---

# Task: CIP-000E — Ruff correctness gate

> Implements part of CIP-000E phase 1 (HOW).

## Description

Add Ruff to the dev group and run it in CI on `vongole` and `tests`, with only the
rules that report likely bugs: syntax errors (`E9`), shadowed definitions (`F811`),
undefined or unbound names (`F821`, `F822`, `F823`) and bare excepts (`E722`).

The two undefined names that Ruff reports today are fixed first, in
`2026-12-27_cip000e-mppca-missing-imports`.

## Acceptance Criteria

- [ ] `ruff>=0.17.0,<0.18` is in the dev group and `uv.lock`, matching lynguine
- [ ] `pyproject.toml` has the Ruff config with the six rules above
- [ ] `uv run ruff check vongole tests` passes
- [ ] The gate reports both missing imports when run on the code before the fix
- [ ] The Python Tests workflow runs the check on Python 3.12 and 3.13

## Implementation Notes

- Do not add style rules, `ANN`, mypy or formatting here. They are later phases of
  CIP-000E.
- The `uv.lock` change should add Ruff and nothing else.

## Related

- CIP: 000E (phase 1)
- lynguine `2026-10-11_introduce-ruff-minimal-lint`

## Progress Updates

### 2026-12-27

Task created.
