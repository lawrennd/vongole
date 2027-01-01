---
id: "2027-01-01_cip000e-remaining-lint"
title: "CIP-000E: Clear the remaining lint findings and widen the Ruff gate"
status: "In Progress"
priority: "Medium"
created: "2027-01-01"
last_updated: "2027-01-01"
category: "infrastructure"
related_cips: ["000E"]
github_prs: []
owner: "lawrennd"
dependencies:
- "2026-12-27_cip000e-ruff-correctness-gate"
tags:
- backlog
- infrastructure
- vongole
- cip000e
- lint
- ruff
---

# Task: CIP-000E — Remaining lint rules

> Implements CIP-000E phase 2 (HOW).

## Description

Widen the Ruff gate from likely bugs to the lint rules in CIP-000E: import placement and
statement style (`E4`, `E7`), all Pyflakes rules (`F`), import order (`I`), modern syntax
(`UP`), and two patterns that hide bugs (`B006`, `B904`).

Ruff 0.17.8 reports 176 findings on `vongole` and `tests` at `c8386e6`:

| Rules | Count |
|---|---|
| Import order (`I001`) | 61 |
| Modern syntax (`UP`) | 95 |
| Unused imports (`F401`) | 20 |

## Acceptance Criteria

- [ ] `pyproject.toml` selects `E4`, `E7`, `E9`, `F`, `I`, `UP`, `B006` and `B904`
- [ ] `uv run ruff check vongole tests` passes
- [ ] Each unused import is checked before it is removed, and re-exports are kept
- [ ] Stored evidence is regenerated, with only code digests and dates changed
- [ ] Goldens, examples and specs are unchanged
- [ ] The full test suite and `uv run ty check` pass

## Implementation Notes

- No annotations (phase 4) and no `ruff format` (phase 6). `UP` rewrites annotations that
  exist, such as `Optional[X]` to `X | None`, and adds none.
- No behaviour changes. A bug found on the way gets its own task.
- Code digests cover whole source files, so these edits make stored evidence out of date
  and claims stale. Regenerate the evidence here. Claims are for their author to renew.

## Related

- CIP: 000E (phase 2)
- lynguine CIP-0042, which already has these rules

## Progress Updates

### 2027-01-01

Task created.
