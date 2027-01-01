---
author: "Neil D. Lawrence"
created: "2026-12-20"
id: "000B"
last_updated: "2027-01-01"
status: "Closed"
compressed: false
related_requirements: ["0002"]
related_cips: ["0009", "0007"]
tags:
- cip
- compute
- arguments
- coercion
- missing-values
- admission
title: "Missing stored values fall back to function defaults for typed scalar inputs"
---

# CIP-000B: Missing stored values fall back to function defaults for typed scalar inputs

> **Note**: CIPs describe HOW to achieve requirements (WHAT).
> This CIP was split out of CIP-0009, which first proposed it as an interim
> change inside the VQ fit/figure CIP.

## Status

- [x] Proposed - Initial idea documented
- [x] Accepted - Approved, ready to start work
- [x] In Progress - Actively being implemented
- [x] Implemented - Work complete, awaiting verification
- [x] Closed - Verified and complete (2027-01-01)
- [ ] Rejected - Will not be implemented
- [ ] Deferred - Postponed

## Summary

When a YAML page feeds an admitted function from a stored field, the field is
empty until the first save. The value arrives as `None`, `""` or NaN. Today
such a value reaches the function, and any function that converts its input
(`int(n_vq)`) raises. This CIP makes vongole omit a missing value for a typed
scalar input (`int`, `float`, `bool`) when the function declares a default for
that parameter, so the default applies.

The change sits in `admitted_compute_entries`, the point where vongole hands
callables to the engine. It needs no new lynguine release. It supports
REQ-0002: a restricted page works from YAML alone, without each function
guarding its own empty inputs.

## Motivation

`dods-pub-dialogue/03_cluster.md` crashed on load with
`ValueError: cannot convert float NaN to integer`. `n_vq` is both a knob and an
output column, so the store holds NaN for it before the first fit.
`vongole.functions.grain.vq.subject_vq_fit` computes `int(n_vq)`
(`vq.py:100`) and has no guard. Referia's copy guards every knob with local
`_as_int` / `_as_float` / `_as_bool` helpers, and the same helpers are repeated
across `referia/assess/compute/` (`compare.py`, `verify.py`, `sequence.py`,
`multiverse.py`, `vq.py`). CIP-0008 needed the same fix in
`llm_embed_extraction_phrases`, where `l2_normalise` is a Checkbox field and is
NaN before the first save. Each function repeats the guard, and each new one
can forget it.

### What lynguine already provides, and what it does not

lynguine CIP-001F (Closed) adds Spec-driven argument coercion: the engine
asks `resolve_arg_types(fname)` for the declared types and coerces present
values. `vongole.Compute.resolve_arg_types` already returns `Spec.inputs`. That
mechanism does not cover this problem, for two reasons.

1. **It passes missing values through on purpose.** `_coerce_compute_arg`
   returns `None` and scalar NA unchanged ("store empties"). The function still
   receives NaN, so `int(NaN)` still raises.
2. **It is not in a release.** The CIP-001F code is in the lynguine repository
   but not in lynguine 0.1.2 on PyPI, which is the version vongole requires
   and the version installed in the study environments. Against 0.1.2,
   `resolve_arg_types` is never called.

So a fix that waits for lynguine would leave the studies broken. A fix inside
the engine's argument resolution would also change the meaning of "missing" for
every engine user, not only for vongole's admitted components.

## Detailed Description

### Rule

At the point vongole emits an admitted component to the engine, wrap the
callable. On each call, for every keyword argument that satisfies **all** of:

1. the name is in `Spec.inputs` with a scalar type: `int`, `integer`,
   `float`, `number`, `bool` or `boolean` (the audit found `number` on 12
   inputs, more than `float`; lynguine's coercion accepts the same aliases);
2. the value is *missing*: `None`, `""`, or a scalar NaN/NA (`pandas.isna` on a
   scalar; lists, arrays, mappings and non-empty strings are never missing);
3. the implementation's signature gives that parameter a default;

drop the keyword so Python applies the default. Present values are passed
through unchanged. A required parameter (no default) is also passed through
unchanged: omitting it would turn a clear error into a confusing
`missing argument`, and silently choosing a value is not this CIP's job.

### Declaring the knobs pages pass (added after the audit, 2026-12-20)

The wrapper only sees `Spec.inputs`. The audit (backlog task
`2026-12-20_cip000b-audit-nan-handling`) found 26 declared scalar inputs but
53 scalar knobs with defaults that are **not** declared, many converted with a
bare `int(...)`. The study pages pass most of them. A NaN in any of them would
still crash.

The fix is to declare them, not to infer types from defaults. `Spec` is the
admitted contract (verified-component-registry tenet), and the same
declarations are what lynguine CIP-001F reads through `resolve_arg_types` when
it is released. Inferring from a default would add a second, implicit contract.

Scope: knobs that a dods study page passes via `row_args`, confirmed against
the page YAML across `dods-pub-dialogue`, `dods-ai-dialogue` and
`dods-research-mail`:

| Component | Knobs declared (`Spec.version` → `"2"`) |
|---|---|
| `subject_vq_fit` | `kmeans_n_init`, `kmeans_max_iter` (the `vq_walk_*` knobs move to `vq_walk_figure` in CIP-0009 and are declared there) |
| `subject_grain_fit` | `sigma2`, `em_accept`, `kmeans_n_init`, `kmeans_max_iter` (`k` is literal `args` only) |
| `subject_grain_seed_fit` | `sigma2`, `em_accept` |
| `subject_grain_propose_split` | `em_accept` (`mass_threshold` is not passed on any page) |
| `subject_grain_undo_split` | `sigma2` (`04_grain.md` passes `sigma2` via `row_args`) |
| `subject_grain_reset` | `n_clusters`, `sigma2`, `em_accept`, `kmeans_n_init`, `kmeans_max_iter`; and give `seed` (plus those forwarded knobs) named defaults on `subject_grain_reset` so its direct Python call to `subject_grain_fit` does not forward NaNs |
| `llm_extract_phrases` | `min_words`, `max_words`, `max_items`, `quote_support_threshold` |
| `llm_embed_extraction_phrases` | `l2_normalise`, `pca_dim` |
| `run_format_share_compare` | `min_mass`, `n_boot`, `seed`, `min_gap` |
| `run_basis_share_compare` | `n_boot`, `seed`, `min_gap` (`min_mass` is not a parameter here) |
| `run_document_distance_analysis` | `min_mass`, `n_perm`, `seed` (`n_components` is literal `args` only) |
| `run_rebuild_speaker_turns` | `labelled_min_share`, `treat_speaker_1_as_facilitator` |
| `run_kind_reconstruction` | `n_folds`, `seed`, `ngram_min`, `ngram_max`, `min_df`, `max_features`, `C`, `verified_only` |

Step 1 of the plan confirms each row against the page YAML before editing,
because the grep matched `key: value` lines and some may be literal `args`
rather than stored fields. Knobs no page passes (for example LLM
`temperature`) stay undeclared.

A knob whose default is `None` (`k`, `sigma2`, `em_accept` on some
components) is declared with its scalar type. A NaN is then dropped, the
parameter takes `None`, and the function's existing `is None` branch applies.

Each component whose `Spec.inputs` grows gets its `Spec.version` bumped, so
stored evidence (`spec@<version>`) records the contract change, and
`seeds.json` is regenerated.

### Where it sits

`admitted_compute_entries` currently emits `"function": impl.callable`. It
will emit a thin wrapper built with `functools.wraps`, so `__name__`,
`__doc__`, `__wrapped__` and `inspect.signature` are those of the original.
The registry keeps the raw callable. L0 signature checks, L1 properties and
stored evidence therefore describe the function as written, and calling a
function directly in Python is unchanged. Only calls routed through the engine
get the behaviour.

The wrapper is built once per entry from `Spec.inputs` and the signature, not
re-inspected per call, and it is skipped when the entry has no scalar inputs
with defaults.

### Present values

Coercion of present values (`"64"` to `64`, `"false"` to `False`) belongs to
lynguine CIP-001F and is out of scope here. When 001F is released and vongole
raises its lynguine floor, `resolve_arg_types` starts working and this CIP's
wrapper stays correct beside it: 001F coerces what is present, the wrapper
drops what is absent. Until then, functions that must accept stored strings
(for example `llm_embed_extraction_phrases` and its local `_coerce_bool`) keep
their local handling.

### Why not the alternatives

| Option | Why not |
|---|---|
| Per-function `_as_int` helpers (referia's approach) | Repeats the guard in every function; each new function can forget it. |
| Change the engine so missing arguments are omitted | Changes meaning for every lynguine user and needs a lynguine release. Worth proposing upstream later (see Open Questions). |
| Make coercion in `Compute` (CIP-0009's first draft) | `Compute` does not build the call; the engine does, so there is no clean hook. `admitted_compute_entries` is the seam vongole owns. |
| Treat `None` as the function's own concern | `None` already works where a function checks it. NaN and `""` do not, and the store produces all three. |

### Behaviour change (audited)

A function that inspected NaN itself would now receive its default instead.
The audit found none: guarded functions check only `is None`, so NaN currently
crashes or leaks through, and the default is the intended meaning in every
case.

### Interaction with lynguine CIP-001F once released

001F coerces declared inputs inside the engine, before the wrapper runs. It
passes NaN and `None` through, so they still reach the wrapper and are
dropped. It raises on `""` for `int` and `float`, so with 001F an empty-string
knob becomes an error rather than a default. Declaring more inputs widens that
effect. The upstream proposal (step 8) should ask 001F to treat `""` as missing
for scalar types.

## Implementation Plan

1. **Audit** (done 2026-12-20): see the backlog task for the table.
2. **Wrapper**: add `_omit_missing_defaults(spec, fn)` in `registry.py`, with
   `functools.wraps`, built once per entry; apply it in
   `admitted_compute_entries`. Scalar types include the aliases above.
3. **Missing test**: a single helper shared with the wrapper that recognises
   `None`, `""`, `float('nan')`, `numpy.nan` and `pandas.NA` and nothing else.
4. **Declare page-fed knobs**: confirm each row of the table against the page
   YAML; add the knobs to `Spec.inputs` in `seeds.py`; give
   `subject_grain_reset` a named `seed` default; bump `Spec.version` for each
   changed component; regenerate `seeds.json` with `VONGOLE_REVERIFY_L1=1`.
5. **Tests** (`tests/test_cip000b_missing_args.py`): see Testing Strategy.
6. **Use in the VQ fit**: with this CIP in place, CIP-0009's `subject_vq_fit`
   needs no `_as_*` helpers. A page with an empty store loads and fits with
   `n_vq=64`.
7. **Release** with the next alpha.
8. **Upstream** (separate, optional): propose a `missing: omit` option to
   lynguine CIP-001F coercion, including `""` for scalar types, then delete
   the wrapper.

## Backward Compatibility

Alpha (`0.1.0a*`). The only change is for engine calls that pass a missing
value to a typed scalar input that has a default: they now get the default
instead of the missing value. Calls that crashed on such a value now succeed.
Direct Python calls are unchanged. The wrapper does not touch present values or
required parameters. Declaring knobs changes `Spec.inputs` for about a dozen
components: their `Spec.version` is bumped and `seeds.json` is regenerated, but
function signatures and behaviour on present values do not change.

## Testing Strategy

- **Omission**: for a test component with `n: int = 64`, calls with
  `None`, `""`, NaN and `pandas.NA` through the emitted entry all receive 64.
- **Present values pass through**: `0`, `False`, `0.0` and a real string are
  not treated as missing.
- **Required parameters untouched**: a missing value for a parameter without a
  default is passed on unchanged.
- **Non-scalar inputs untouched**: an empty list, an empty array and an empty
  mapping are not dropped.
- **Introspection**: `inspect.signature` and `__wrapped__` of an emitted
  function match the registered callable; the registry still holds the raw one.
- **Type aliases**: `number`, `integer` and `boolean` inputs are covered
  (`text_summarizer.fraction` with NaN gives 0.1).
- **Declared knobs**: for each component in the table, a NaN knob through the
  emitted entry gives the default; `subject_grain_reset` with NaN `seed`
  gives its new named default.
- **Evidence**: `pytest tests/test_seeds.py` passes after regeneration; changed
  components record the bumped `spec@<version>`.
- **End to end** through `vongole.Compute` against released lynguine 0.1.2,
  with NaN in a stored `int` field: the call uses the default. The same test
  runs against a lynguine with CIP-001F to show the two cooperate.

## Related Requirements

- [REQ-0002](../requirements/req0002_restricted-compute-profile.md): a
  restricted page works from YAML alone, without per-function guards.

## Implementation Status

- [x] Audit of functions that handle NaN themselves
- [x] Wrapper in `admitted_compute_entries`
- [x] Declare page-fed knobs in `Spec.inputs`; version bumps; evidence
- [x] Tests
- [x] Release (0.1.0a11, 2026-12-20)
- [ ] Upstream proposal to lynguine (optional)

## Open Questions

- **Present-value coercion until 001F ships.** Should vongole coerce present
  `int`/`float`/`bool` values in the same wrapper as an interim, since the
  released engine does not? This CIP leaves it out to avoid a second
  implementation of 001F. Including it is about ten lines, and idempotent once
  001F arrives.
- **`str` inputs.** Should an empty string for a `str`-typed input with a
  default also fall back? An empty string can be a real value, so this CIP
  excludes `str`.
- **Upstream.** Is `missing: omit` better as a lynguine coercion option or as
  a per-function Spec marker?

## References

- `vongole/registry.py` (`admitted_compute_entries`)
- `vongole/assess/compute.py` (`resolve_arg_types`)
- `vongole/functions/grain/vq.py` (`int(n_vq)` at line 100)
- lynguine `assess/compute.py` (`_coerce_compute_arg`, CIP-001F); not in
  lynguine 0.1.2 on PyPI
- CIP-0009 (VQ fit/figure split; first draft of this change)
- CIP-0008 (`l2_normalise` coercion in `llm_embed_extraction_phrases`)
