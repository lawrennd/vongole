---
id: "2027-01-01_cip000e-remaining-lint"
title: "CIP-000E: Clear the remaining lint findings and widen the Ruff gate"
status: "Completed"
priority: "Medium"
created: "2027-01-01"
last_updated: "2027-01-01"
category: "infrastructure"
related_cips: ["000E"]
github_prs: [70]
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

- [x] `pyproject.toml` selects `E4`, `E7`, `E9`, `F`, `I`, `UP`, `B006` and `B904`
- [x] `uv run ruff check vongole tests` passes
- [x] Each unused import is checked before it is removed, and re-exports are kept
- [x] Stored evidence is regenerated, with only code digests and dates changed
- [x] Goldens, examples and specs are unchanged
- [x] The full test suite and `uv run ty check` pass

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

### 2027-01-01 (implementation)

All findings cleared. Setting `known-first-party`, as lynguine does, brought them from 176
to 139, because Ruff had taken `vongole` for a third-party package in the tests. Of the 20
unused imports, 16 are removed. The other four are private names that
`grain/catalogue.py` re-exports for existing callers, so that file is exempt from `F401`.

A comparison of syntax trees found no change beyond imports and the `UP` rewrites.
Evidence is regenerated: 45 of 61 components have a new code digest, and specs and
examples are unchanged.

49 claims on 18 components become stale, in addition to 49 that were stale before. They are
left for their author to renew. One policy test relied on a shipped claim that is now
stale, so it makes its own. Another listed the imports that `figures.py` may use, and now
allows `collections`.

### 2027-01-01 (CI)

PR 70 passes on Python 3.12 and 3.13, with the wider rules running, and is merged.
