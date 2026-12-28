---
id: "2026-12-28_bind-evidence-to-implementation"
title: "Stored evidence still attaches after a function's code changes"
status: "Completed"
priority: "High"
created: "2026-12-28"
last_updated: "2026-12-28"
category: "bugs"
related_cips: ["0004", "000F"]
github_prs: [55]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- bugs
- vongole
- evidence
- digest
---

# Task: Tie stored evidence to the implementation

> Completes the stored evidence in CIP-0004. Also phase 1 of CIP-000F, but does not depend
> on that CIP being accepted.

## Description

Stored L1 evidence is meant to show that a function passed its property checks. When it is
loaded, `attach_stored_l1` compares the module, qualified name, spec version and examples
hash. It does not look at the code, so evidence from an old version of a function attaches
to a new one.

To reproduce: replace `vongole.functions.numeric.add` with a function that returns 999,
keeping `__module__` and `__qualname__`, then call `load_seeds()` with
`VONGOLE_REVERIFY_L1` unset. `add` is admitted at L1.

L2 gates have the same problem, because `attach_stored_higher_gates` reads them from the
same record.

The lynguine CIP-0007 verification note specifies a content hash for each implementation.
It was not implemented.

## Acceptance Criteria

- [x] Each record in `seeds.json` has a digest of the implementation
- [x] Changing a function's code without regenerating evidence makes `load_seeds()` refuse
      it, with a message that names the component and `VONGOLE_REVERIFY_L1=1`
- [x] The same happens when a `vongole.functions` helper it imports changes, including
      through another helper
- [x] Changing an unrelated module, or registry code, does not invalidate the evidence
- [x] A record with no digest is refused, not accepted silently
- [x] The digest is the same on macOS and Linux, on supported Python versions, and in an
      editable install and a built wheel
- [x] Computing digests does not import optional packages or run any component
- [x] `seeds.json` is regenerated, and the full test suite passes

## Implementation Notes

- Hash the source of the defining module and of every `vongole.functions.*` module it
  imports, directly or indirectly. Find imports by parsing the source, and include imports
  inside functions, which the optional extras rely on.
- Do not follow imports into `vongole.registry`, `vongole.candidates`, `vongole.seeds` or
  `vongole.evidence`. Nine of the 59 components (all in grain) reach almost the whole
  package that way.
- Hash module names with their contents, in sorted order, after normalising line endings.
  Avoid `ast.dump`, whose output varies between Python versions.
- Whole modules are hashed, so editing a comment also invalidates evidence. This is simple
  and errs on the safe side. The cost is an extra regeneration, which re-fits grain.
- Imports built at run time, for example with `importlib`, are not seen. Say so in the
  docstring.
- Third-party versions are out of scope here. CIP-000F records them with claims.
- Adding a required field changes the record format, so increase
  `EVIDENCE_FORMAT_VERSION`.
- `2026-12-21_seeds-json-date-churn` touches the same writer. With a digest in the record,
  `recorded` can be kept when nothing else has changed, so consider doing them together.

## Related

- CIP: 0004 (stored evidence), 000F (signed claims)
- Backlog: `2026-12-21_seeds-json-date-churn`, `2026-12-06_cip0004-stored-evidence`
- Code: `vongole/evidence/__init__.py`, `vongole/seeds.py`

## Progress Updates

### 2026-12-28

Task created. Gap reproduced on `main` at `978688a`.

### 2026-12-28 (implementation)

Implemented on branch `evidence-implementation-digest`, in `vongole/evidence/digest.py`.
Record format is now 2, and `seeds.json` is regenerated.

- The digest also checks that a function's code comes from a file it covers. This catches a
  function replaced at run time, as in the example above. Four grain functions are defined
  in `mppca/subjects.py` but labelled `mppca`, so the check uses the covered files, not
  only the module's own file.
- All 59 digests match in an editable install and in a built wheel, on Python 3.12 and
  3.13, on macOS. Linux is left to CI, so that criterion is still open.
- The date churn in `seeds.json` is not addressed here.

### 2026-12-28 (CI)

PR 55 passes on Ubuntu with Python 3.12 and 3.13, including the test that compares every
stored digest with the code. All criteria are met.
