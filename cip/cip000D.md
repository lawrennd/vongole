---
author: "Neil D. Lawrence"
created: "2026-12-27"
id: "000D"
last_updated: "2026-12-27"
status: "Closed"
branch: "cip000D-python-312-floor"
github_prs: [47, 48]
compressed: false
related_requirements: ["0004"]
related_cips: ["0007"]
tags:
- cip
- packaging
- python-version
- python-liquid
- typing
title: "Floor Python at 3.12 and align the engine extra with lynguine CIP-0022"
---

# CIP-000D: Floor Python at 3.12 and align the engine extra with lynguine CIP-0022

> **Cross-repo note**: The stack-wide HOW lives in lynguine
> [CIP-0022](https://github.com/lawrennd/lynguine/blob/main/cip/cip0022.md)
> (Closed 2026-12-26). This CIP is the vongole-local plan: package metadata,
> CI, the `[engine]` Liquid pin, and which 3.12 language or typing changes
> belong in the same change.

## Status

- [x] Proposed - Initial idea documented
- [x] Accepted - Approved, ready to start work (2026-12-27)
- [x] In Progress - Actively being implemented (2026-12-27)
- [x] Implemented - Work complete, awaiting verification (2026-12-27)
- [x] Closed - Verified and complete (2026-12-27)
- [ ] Rejected - Will not be implemented
- [ ] Deferred - Postponed

## Summary

Raise vongole’s supported Python floor from `>=3.11.5` to `>=3.12`, drop the
interim `[engine]` pin `python-liquid>=2,<3` once `[engine]` resolves a
Liquid-3 lynguine, and record which 3.12 typing or design changes are in
scope. The floor exists so `pip install vongole[engine]` cannot advertise
Python 3.11 after lynguine and Liquid 3 require 3.12.

A partial working tree already edits `pyproject.toml`, the two GitHub
workflows, and `uv.lock`. That tree still pins lynguine at `76142b6`
(2026-12-05, Liquid 2) and rewrites `vongole/evidence/seeds.json` dates.
This CIP treats the floor bump as unfinished until the lock, pin, and
out-of-scope evidence file are settled.

## Motivation

Lynguine CIP-0022 moved lynguine to python-liquid 3 and Python `>=3.12`.
Liquid 3 itself requires Python `>=3.12`. Vongole still publishes
`requires-python = ">=3.11.5,<4.0"` and pins `python-liquid>=2,<3` on
`[engine]` so unconstrained installs cannot pull Liquid 3 under a Liquid-2
lynguine.

That consumer pin was the correct interim. It becomes the wrong pin once
lynguine `main` depends on `python-liquid>=3,<4`. CIP-0022 asks vongole to
drop the pin and floor Python at 3.12 in the same release train, so the
stack stops advertising 3.11.

The floor bump is also the first honest moment to ask whether vongole
should adopt 3.12 typing syntax or a static checker. Those questions are
in this CIP so the packaging change does not silently grow into a
repo-wide annotation rewrite.

## Detailed Description

### Current tree versus the intended floor

Committed `main` (as of 2026-12-27):

| Surface | Current |
|---|---|
| `requires-python` | `>=3.11.5,<4.0` |
| Classifiers | 3.11 and 3.13 |
| CI matrix | 3.11 and 3.13 |
| Publish workflow | 3.11 |
| `[engine]` | `lynguine>=0.1.2` plus `python-liquid>=2,<3` |
| `uv.lock` lynguine | git `main` at `76142b6` |
| Locked python-liquid | 2.3.7 |

Lynguine `origin/main` already has `requires-python = ">=3.12,<4.0"` and
`python-liquid>=3,<4`. PyPI lynguine is still 0.1.2 (`>=3.11`, unpinned
`python-liquid`). Vongole CI installs from `uv.lock`, so a metadata-only
floor bump can stay green while the locked engine remains Liquid 2.

`[tool.uv.sources]` sends uv users to lynguine git `main`. Pip users of a
future release resolve lynguine from PyPI unless a release of Liquid-3
lynguine exists. Dropping the Liquid 2 pin is therefore safe only when
the engine that `[engine]` actually installs is Liquid 3, or when a
remaining pin still protects Liquid-2 lynguine.

### Packaging contract

After this CIP:

- `requires-python = ">=3.12,<4.0"`.
- Classifiers list 3.12 and 3.13, matching the CI matrix.
- CI and publish run on 3.12; CI also keeps 3.13.
- `uv.lock` `requires-python` matches, and 3.11 resolution forks
  (`numpy` 2.4.6, `contourpy` 1.3.3, `scipy` 1.17.1) leave the lock.
- `[engine]` no longer carries `python-liquid>=2,<3` **if** the lock and
  the documented install path resolve lynguine that depends on Liquid 3.
- `vongole/evidence/seeds.json` stays out of the change. Date-only
  rewrites belong to backlog `2026-12-21_seeds-json-date-churn`.

Recommended lock policy: refresh `uv.lock` onto current lynguine `main`
as part of this CIP, then drop the pin. That is the CIP-0022 cascade.
If that refresh fails tests, keep the pin, record the failure in this
CIP, and do not publish a pin-free `[engine]` against Liquid-2 lynguine.

A version bump and PyPI release are out of scope unless a later release
CIP asks for them. Git consumers of `main` see the floor when it merges.

### What dropping 3.11 does and does not unlock

Vongole already required 3.11.5. Most of the modern annotation syntax in
the tree (`list[str]`, `X | None`, `from __future__ import annotations`)
was already legal. Dropping 3.11 unlocks the 3.12 language and typing
surface, plus an honest checker target.

| Change | Available since | Present in vongole today | This CIP |
|---|---|---|---|
| `requires-python` / CI / lock floor | packaging | uncommitted partial edit | In scope |
| Drop `[engine]` Liquid 2 pin after Liquid-3 lynguine | CIP-0022 | uncommitted pin drop; lock still Liquid 2 | In scope, with lock refresh |
| `datetime.UTC` instead of `timezone.utc` | 3.11 | `timezone.utc` in registry and evidence | Optional hygiene, not a 3.12 unlock |
| Retire remaining `Optional[...]` (35 sites in `llm.py`, `phrases.py`, MPPCA) | 3.10 with future annotations | mixed with 157 `\| None` sites | Optional hygiene |
| `typing.Self` on fluent returns such as `KMeans.fit` | 3.11 | `-> KMeans` | Optional hygiene |
| `enum.StrEnum` for effect, evidence, profile names | 3.11 | string frozensets | Out of scope: runtime contract, not a floor side-effect |
| PEP 695 `type` aliases for `CompleteFn` / `EmbedFn` | **3.12** | `CompleteFn = Callable[..., str]` | Optional, small, 3.12-only |
| `@typing.override` on `Compute` methods that override lynguine | **3.12** | untyped overrides (`gcf_`, `gca_`, `_compute_functions_list`, …) | Optional, small, 3.12-only |
| PEP 695 generic functions / classes | **3.12** | no TypeVars in tree | Out of scope: no current generic API |
| `itertools.batched`, `Path.walk` | **3.12** | no call sites that need them | Out of scope unless a later change wants them |
| Introduce pyright or mypy as a CI gate | any supported Python | no checker, no `py.typed` | Out of scope |
| Ruff with `target-version = "py312"` | any supported Python | no ruff; lynguine already uses ruff | Out of scope |
| Tighten seed signatures from `Any` to array protocols | design, not version | numeric/text seeds are `Any` | Out of scope |
| Named `Mapping` returns for `distance` / `share_compare` | design | tuple returns | Out of scope: existing backlog |
| Treat static types as vongole L2 evidence | design | L2 today means property gates (CIP-0005) | Out of scope |

Lynguine CIP-0007 uses L2 to mean static checks. Vongole L2 already means
executable property evidence. This CIP does not redefine that ladder.

Static type checking was never blocked by Python 3.11. A 3.12 floor makes
`python_version = 3.12` honest if a checker is added later. Adding the
checker now would be a first baseline against NumPy, optional sklearn,
and lynguine stubs, with no current CI budget. That belongs in a later
CIP if the maintainer wants it.

The useful 3.12-only increments that fit this packaging CIP are therefore
small: `@override` on the engine subclass, and `type` aliases for the
injected LLM callables. Both make override and alias intent visible
without a tree-wide rewrite.

### Design stance

Keep the runtime design unchanged:

- Registry, Spec, and seed callables stay as they are.
- `[engine]` remains the optional lynguine subclass from CIP-0007.
- `inspect.signature` shims on `Compute.gca_` stay; they track lynguine
  versions, not the Python floor.
- Optional extras (`nlp`, `llm`, `grain`, …) keep their current bounds
  unless the lock refresh forces a resolver change.

Do not use the floor bump as a reason to rewrite numeric seeds, adopt
StrEnum, or start an L2 static-typing programme.

## Implementation Plan

1. Accept this CIP, including the lock-refresh and optional 3.12 typing
   choices recorded in Detailed Description.
2. Restore `vongole/evidence/seeds.json` to `HEAD`. Keep it out of the
   implementation commits.
3. Land the floor: `pyproject.toml`, classifiers, CI matrix, publish
   Python, and `uv.lock` `requires-python`.
4. Refresh `uv.lock` onto current lynguine `main`. Confirm python-liquid
   3.x. Drop `python-liquid>=2,<3` from `[engine]` only after that
   confirmation.
5. If step 4 is accepted as in scope: add `@override` on `Compute`
   overrides and PEP 695 `type` aliases for `CompleteFn` / `EmbedFn`.
   Leave `Optional` retirement and `datetime.UTC` as optional hygiene
   in the same pass only if the diff stays reviewable.
6. Run `uv sync --group dev --extra engine --extra grain` and
   `uv run pytest` on 3.12 and 3.13.
7. Open the vongole PR. Sibling floor PRs in referia and study
   installers stay in their own repositories.

Backlog tasks wait until this CIP moves from Proposed to Accepted.

## Backward Compatibility

**Breaking** for Python 3.11 environments: `pip install vongole` after
this change refuses 3.11. Consumers that must stay on 3.11 keep the last
vongole release that advertised `>=3.11.5`.

`[engine]` installs that still resolve PyPI lynguine 0.1.2 continue to
see Liquid-2 lynguine until that package is released with the CIP-0022
floor. The pin policy above exists so that window does not become an
unguarded Liquid 3 install.

Admitted Spec shapes, YAML names, and evidence artefacts stay unchanged.

## Testing Strategy

- CI matrix `3.12` and `3.13` on `uv sync --group dev --extra engine --extra grain`.
- Import smokes already in `.github/workflows/python-tests.yml`.
- Full `uv run pytest`.
- After a lock refresh: assert the installed engine imports under
  Liquid 3, and that `from vongole import Compute` still works.
- Confirm `git status` stays clean of `seeds.json` after the suite.
- If `@override` or `type` aliases land, the same pytest run is enough;
  this CIP does not add a type-checker job.

## Related Requirements

- [REQ-0004](../requirements/req0004_registry-first-no-hard-lynguine.md) —
  packaging of core versus `[engine]`. This CIP changes the engine extra
  and the interpreter floor of the published package.

## Implementation Status

- [x] CIP drafted (Proposed)
- [x] CIP Accepted; backlog tasks created
- [x] Floor, classifiers, CI, publish, and lock `requires-python`
- [x] Lock refresh to Liquid-3 lynguine and pin drop
- [x] Optional 3.12 typing (`@override`, `type` aliases)
- [x] Tests on 3.12 and 3.13; `seeds.json` left untouched
- [x] PR merged

Closed 2026-12-27 after [PR 47](https://github.com/lawrennd/vongole/pull/47) merged with green CI on Python 3.12 and 3.13. The close-out is [PR 48](https://github.com/lawrennd/vongole/pull/48).

## References

- Lynguine [CIP-0022](https://github.com/lawrennd/lynguine/blob/main/cip/cip0022.md)
- Vongole [CIP-0007](./cip0007.md) (`[engine]` extra)
- Backlog `2026-12-21_seeds-json-date-churn`
- [Python 3.12 typing PEPs](https://docs.python.org/3/whatsnew/3.12.html): PEP 695, `typing.override`
- [python-liquid 3 migration](https://jg-rp.github.io/liquid/migration.html)
