---
id: "2026-12-28_l2-recorded-without-running-checks"
title: "Regenerating evidence records MPPCA L2 without running its checks"
status: "Completed"
priority: "High"
created: "2026-12-28"
last_updated: "2026-12-28"
category: "bugs"
related_cips: ["0004", "0005", "000F"]
github_prs: [56]
owner: "lawrennd"
dependencies: ["2026-12-28_bind-evidence-to-implementation"]
tags:
- backlog
- bugs
- vongole
- evidence
- mppca
---

# Task: Record MPPCA L2 evidence only when its checks pass

> Corrects the L2 evidence added in CIP-0005 Phase 2. CIP-000F plans to sign claims that
> rest on this evidence, so it needs to be sound first.

## Description

The L2 gate `mppca-core-properties` says that the MPPCA core has the mathematical
properties listed in CIP-0005. It is recorded on `subject_grain_seed_fit`,
`subject_grain_propose_split` and `subject_grain_fit`.

With `VONGOLE_REVERIFY_L1=1`, `_admit` in `vongole/seeds.py` calls
`append_mppca_core_l2_to_collected`, which adds the gate to those components without
running any check. The gate's artefact is the path `tests/test_cip0005_phase1_mppca.py`,
which nothing opens. The digest from `2026-12-28_bind-evidence-to-implementation` does not
help: regenerating after a faulty change records the new digest with L2 beside it.

To reproduce: replace `mppca_fit`, `propose_split` and `fit_from_responsibilities` in
`vongole.functions.grain.mppca` with functions that raise, then call
`append_mppca_core_l2_to_collected("subject_grain_fit", {})`. It returns L2 evidence.

## Acceptance Criteria

- [x] Regeneration runs the core property checks and records L2 only if they all pass
- [x] A failing check stops regeneration with a message that names the component and the
      check, and leaves `seeds.json` unchanged
- [x] No function in the package creates this L2 evidence without running the checks
- [x] The checks run from a built wheel, which does not contain `tests/`, and under
      `python -O`, which removes `assert`
- [x] The test suite runs the same checks, with the same cases and tolerances as before
- [x] L2 evidence recorded by the old code, or for a different version of the checks, is
      refused when loaded
- [x] Default loading still runs no checks
- [x] `seeds.json` is regenerated, and the full test suite, `ruff` and `ty` pass

## Implementation Notes

- Move the property checks from the test file into the package. Regeneration and the tests
  then share one definition. The alternatives are weaker: running pytest from
  `load_seeds()` needs a source checkout and a development dependency, and reading a saved
  test report only moves the question of whether the tests ran.
- The golden comparisons stay in `tests/`. They guard the CIP-0005 refactor against
  behaviour changes and are not among the L2 properties.
- Use a digest of the checks as the gate's artefact, so changing the checks also requires
  regeneration.

## Related

- CIP: 0004 (stored evidence), 0005 (MPPCA core properties), 000F (signed claims)
- Backlog: `2026-12-28_bind-evidence-to-implementation`,
  `2026-12-06_cip0005-phase2-evidence`
- Code: `vongole/evidence/__init__.py`, `vongole/seeds.py`,
  `tests/test_cip0005_phase1_mppca.py`

## Progress Updates

### 2026-12-28

Task created. Fault reproduced on `evidence-implementation-digest` at `368179e`.

### 2026-12-28 (implementation)

Implemented on branch `evidence-l2-runs-checks`, which builds on
`evidence-implementation-digest` (GitHub PR 55).

- The checks are in `vongole/evidence/mppca_core.py`, with the cases and tolerances they
  had in the test file. The tests run them from there.
- `verify_mppca_core_properties` runs them and is the only function that creates this L2
  evidence. It replaces `append_mppca_core_l2_to_collected`,
  `mppca_core_properties_gate_record` and `mppca_core_properties_evidence`.
- The gate is now version 2. Its artefact is a digest of the checks and the core modules
  they use, compared on loading.
- Tried in a built wheel: regeneration under `python -O` gives an identical `seeds.json`.
  After editing `em.py` there so that `pi` was wrong, regeneration stopped at
  `row_stochastic_and_pi_mean` and left the file unchanged.
