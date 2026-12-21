---
author: "Neil D. Lawrence"
created: "2026-12-20"
id: "000A"
last_updated: "2026-12-20"
status: "Implemented"
compressed: false
related_requirements: ["0001", "0002", "0005"]
related_cips: ["0001", "0004", "0009"]
tags:
- cip
- registry
- admission
- candidates
- profiles
title: "Staged candidate compute: local trial, profile-gated resolution, promotion to admitted"
---

# CIP-000A: Staged candidate compute: local trial, profile-gated resolution, promotion to admitted

## Status

- [x] Proposed - Initial idea documented
- [x] Accepted - Approved, ready to start work
- [x] In Progress - Actively being implemented
- [x] Implemented - Work complete, awaiting verification
- [ ] Closed - Verified and complete
- [ ] Rejected - Will not be implemented
- [ ] Deferred - Postponed

## Summary

Add a second, separate registry for *candidate* compute: free functions
that live in a study project, not in vongole, and are declared with the
same `Spec` as admitted components. Candidates resolve only under a new
`development` profile that the operator selects at server or harness
start and that names the directories candidates may be loaded from.
Under `restricted`, candidates fail closed. Promotion moves the
function into vongole, adds L1 evidence, and admits it under the same
name, so YAML does not change. This implements REQ-0005.

## Motivation

vongole admits only functions from `vongole.*` modules
(`_IMPORT_ALLOWLIST_PREFIXES` in `registry.py`). The comment in
`assess/compute.py` notes that "app-local parallel admission is not
present in this package". As a result, a study that needs a new
function has two bad options.

1. **Stub it.** All four grain figure builders in
   `functions/grain/figures.py` return `{}`. dods-pub-dialogue
   `04_grain` fits and splits correctly but draws nothing.
2. **Reference a name that does not exist.** The previous `04_grain`
   called `group_lenses_and_soft_weights`, which failed at click time.

Both hide the real state from the reviewer. Admitting straight into
vongole is the other path, but it forces a release and L1 evidence
before anyone knows whether the function is the right one. This is the
opposite of tempered verification.

The verified-component-registry tenet is about admission being a
deliberate act, not about forbidding experimentation. A candidate stage
makes the deliberate act visible: what is admitted, what is merely
being tried, and what promotion still requires.

## Detailed Description

### Stages

| Stage | Where the code lives | Gate | Resolves under |
|---|---|---|---|
| Candidate | Study project, e.g. `_compute/*.py` | L0: declared `Spec` matches the signature | `development` only |
| Admitted | `vongole.*` module | L0 + L1 (properties and examples), as now | `restricted`, `unrestricted`, `development` |

There is deliberately no intermediate "candidate inside vongole" stage. If
the code is in vongole, it should be admitted. Two stages keep the
question a reviewer asks simple: is this name admitted or not?

### Candidacy is not an evidence level

`EVIDENCE_LEVELS` measures how well a component is verified. Candidacy
records where the code came from and that nobody has reviewed it for
inclusion. Folding it into the levels (for example "L0 means
candidate") would let a future change to `minimum_evidence` silently
expose candidates under `restricted`. Candidates therefore live in a
separate registry (`_CANDIDATES`), never in `get_registry()`, and
`admitted_compute_entries()` never returns them.

### Declaring a candidate

```python
# dods-pub-dialogue/_compute/grain_figures.py
from vongole.candidates import candidate, Spec

@candidate(
    "local_uq_plotly_spec",
    Spec(inputs={"embeddings": "array", "responsibilities": "array", "focus": "int"},
         outputs={"uq_spec": "mapping"}, effect="pure"),
    note="Port of referia.util.plotly_figures.local_uq_plotly_spec",
)
def local_uq_plotly_spec(embeddings, responsibilities, focus=0, ...):
    ...
```

The decorator runs the existing L0 `check_spec_signature`. It rejects
bound methods, and it rejects any name already in the admitted registry
or in `lynguine_access_names()`.

### The `development` profile and loading

- `VALID_PROFILES` gains `development`. It is `unrestricted` plus
  candidates.
- Candidates are imported only from `candidate_paths`. These are given
  to `Compute(...)` by the *operator*, for example a server flag such as
  `referia serve --compute-profile development --candidate-path _compute`
  or `make_development_compute(candidate_paths=[...])` in a harness.
  Paths must resolve inside the project root.
- A page's front matter cannot set `development` or `candidate_paths`. If
  it tries, the server refuses to load the page. Otherwise a page could
  escalate its own trust.
- Under `restricted` or `unrestricted`, `gcf_` and `gca_` for a candidate
  name raise an error such as: "'local_uq_plotly_spec' is a candidate
  (origin `_compute/grain_figures.py`), not admitted; available only under
  compute_profile='development'".

### Figure builders and other internal call sites

Some call sites are internal. For example, `rebuild_uq_by_topic` calls
`local_uq_plotly_spec` directly rather than through YAML. For these,
vongole's stub becomes a lookup: under `development`, if a candidate of
that name is registered, call it; otherwise keep the current empty
result. The candidate is then exercised in the real pipeline before
promotion. Under `restricted`, the lookup never consults candidates.

### Reviewer visibility

`Compute` records each candidate name it resolves during a session.
referia surfaces this as a banner on any page that used one, for
example "Unadmitted compute used: local_uq_plotly_spec", and in
`named_store_status`. This belongs to referia; this CIP only exposes
`candidates_used()`.

### Promotion

`vongole candidates report` lists each loaded candidate with its origin,
its `Spec`, and what promotion still needs: a module under `vongole.*`,
`Spec.properties`, examples, and stored L1 evidence. Promotion is a
normal admission PR. It keeps the same name. Once the admitted entry
exists, the candidate is rejected as a shadow, which forces the local
copy to be deleted.

### First users

The grain figure builders (`local_uq_plotly_spec`,
`proposed_split_plotly_spec`, `cluster_pca_plotly_spec`,
`cluster_dendrogram_plotly_spec`) can start as candidates in
dods-pub-dialogue, ported from `referia/util/plotly_figures.py`. They are
then promoted by a sibling CIP.

The VQ walk is not a first candidate. CIP-0009 (Accepted) admits
`vq_walk_figure` and the real projection-walk builder directly, with a golden
test against referia's output, because that builder is already settled and
needed now. It is the last figure builder admitted without staging; later
builders use this route.

## Implementation Plan

1. **Candidate registry**: add `vongole/candidates.py` with `candidate`
   decorator, `_CANDIDATES`, `list_candidates()`, shadow checks, and L0
   signature check reuse.
2. **Profile**: add `PROFILE_DEVELOPMENT`; `Compute(..., candidate_paths=)`
   loads candidates only for that profile, with path confinement to the
   project root.
3. **Resolution**: extend `_compute_functions_list`, `gcf_`, `gca_` so
   candidates appear only under `development`; candidate-specific error
   text under other profiles; `candidates_used()` tracking.
4. **Internal stubs**: convert `functions/grain/figures.py` stubs into
   candidate-aware lookups (development only).
5. **Harness and report**: `make_development_compute`,
   `vongole candidates report`.
6. **referia (separate CIP in referia)**: operator-level flag for
   profile and paths, refusal of page-level escalation, candidate banner.
7. **First candidates**: grain figure builders in dods-pub-dialogue
   `_compute/`, verified against `04_grain`.

## Backward Compatibility

The `restricted` and `unrestricted` profiles behave exactly as now. Nothing
is admitted or removed. `development` is opt-in, and the default stays
`restricted` in referia. The stubs keep returning `{}` unless a candidate
is registered under `development`.

## Testing Strategy

- **Restricted fails closed.** Under `restricted`, a registered candidate
  name raises the candidate-specific error, and
  `admitted_compute_entries()` never lists it, whatever
  `minimum_evidence` is set to.
- **Shadowing.** A candidate that shadows an admitted name or a lynguine
  access name is rejected at declaration.
- **Path confinement.** A `candidate_paths` entry outside the project
  root is refused.
- **No page escalation.** Page-level `compute_profile: development` is
  refused. This test lives in referia.
- **Usage tracking.** `candidates_used()` reports exactly the candidates
  invoked.
- **Promotion.** Once a name is admitted, the old candidate declaration
  fails as a shadow.

## Open Questions

- **Profile shape.** Should `development` be a profile of its own, or
  `unrestricted` plus `candidate_paths`? This CIP proposes a separate name
  so that "candidates possible" is explicit in logs and errors.
- **Candidate location.** Should candidates live in `_compute/` inside
  each study repository, or in one shared local directory used across
  studies?

## Related Requirements

- REQ-0005: staged candidate compute (primary)
- REQ-0001: admission through a verified registry (unchanged gates for promotion)
- REQ-0002: restricted profile (must remain unaffected)

## Implementation Status

- [x] Candidate registry and decorator
- [x] `development` profile with operator-supplied paths
- [x] Profile-gated resolution and candidate errors
- [x] Candidate-aware figure stubs
- [x] Harness and promotion report
- [x] referia operator flag, escalation refusal, banner (referia CIP-002A)
- [ ] First candidates: grain figure builders

## References

- `vongole/registry.py` (`_IMPORT_ALLOWLIST_PREFIXES`, `check_spec_signature`)
- `vongole/assess/compute.py` (profiles; "app-local parallel admission" note)
- `vongole/functions/grain/figures.py` (stubbed builders)
- `referia/util/plotly_figures.py` (existing figure implementations)
- CIP-0009 (VQ fit/figure split)
