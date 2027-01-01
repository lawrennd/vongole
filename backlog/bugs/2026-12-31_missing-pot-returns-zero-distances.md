---
id: "2026-12-31_missing-pot-returns-zero-distances"
title: "run_document_distance_analysis returns zero distances when POT is missing"
status: "Completed"
priority: "High"
created: "2026-12-31"
last_updated: "2027-01-01"
category: "bugs"
related_cips: ["0002", "0003"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- bug
- vongole
- distance
---

# Task: Raise an error when POT is missing, instead of returning zeros

## Description

`run_document_distance_analysis` needs the POT package (`vongole[distance]`) to work out
distances between documents. Without it, `emd_distance_matrix` raises a clear error:

> POT is required for EMD. Install: pip install 'vongole[distance]'

`run_document_distance_analysis` catches that error. It returns a distance matrix of zeros, map
coordinates of zero and empty tests. The only sign is a note in the Markdown output.

A page that saves the result replaces good distances with zeros. This was found when a study
was moved to a new installation that did not include POT.

The fallback came with the port from referia (CIP-0002). No reason for it is recorded.
CIP-0003 gives reasons for fallbacks for spaCy, matplotlib and scikit-learn, but not for POT.
The task that filled the extras asked for an error that names the missing extra.

The tests did not show the problem because CI does not install POT. The two tests that call
the function there were checking the zeros.

## Acceptance Criteria

- [x] Without POT, `run_document_distance_analysis` raises the existing error and returns nothing
- [x] A test covers the missing package, whether or not POT is installed
- [x] A test checks that the distances are not zero when POT is installed
- [x] CI installs the `distance` extra, so its tests use the real calculation
- [x] The component's version goes up, and its evidence is regenerated with POT installed

## Implementation Notes

- The change is in `vongole/functions/distance.py`.
- `VONGOLE_REVERIFY_L1=1` now needs the `distance` extra, because it runs the function.
  Loading the components from stored evidence does not.
- The claims (CIP-000F) for `run_document_distance_analysis` and `run_rebuild_speaker_turns`
  go stale. The author renews them.
- referia has its own copy of this function with the same fallback, and a test that expects it.
  That is for a task in referia.

## Related

- CIP: 0002, 0003
- Backlog: `backlog/features/2026-12-05_cip0002-wave2-remaining-b-admission.md`
- Backlog: `backlog/infrastructure/2026-12-05_populate-family-extras-deferred-seeds.md`

## Progress Updates

### 2026-12-31

Task created. Cause found.

### 2026-12-31 (implementation)

Fixed on branch `distance-missing-pot-error`. The full test suite passes with POT installed.
Without it, the tests that need the calculation fail with the install message.

Six other components use code from `distance.py`, so their evidence was regenerated too:
`ppca_coverage_walk`, `run_basis_reconstruction`, `run_kind_reconstruction`,
`run_lens_reconstruction`, `run_rebuild_speaker_turns` and `run_stories_follow_stories`.

### 2027-01-01 (completed)

Merged in PR 68, with CI passing on Python 3.12 and 3.13. The claims that went stale are still to be
renewed by the author. referia has the same fix in its PR 226.
