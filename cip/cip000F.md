---
author: "Neil D. Lawrence"
created: "2026-12-28"
id: "000F"
last_updated: "2026-12-28"
status: "Proposed"
compressed: false
related_requirements: ["0006", "0001", "0002"]
related_cips: ["0004", "000A"]
tags:
- cip
- registry
- claims
- signing
- policy
title: "Signed claims about compute, checked against an organisation's policy"
---

# CIP-000F: Signed claims about compute, checked against an organisation's policy

## Status

- [x] Proposed - Initial idea documented
- [ ] Accepted - Approved, ready to start work
- [ ] In Progress - Actively being implemented
- [ ] Implemented - Work complete, awaiting verification
- [ ] Closed - Verified and complete
- [ ] Rejected - Will not be implemented
- [ ] Deferred - Postponed

## Summary

Let a component carry claims such as "uses no generative AI", tie each claim to the exact
code it describes, and let a named person or organisation sign it. An operator selects a
policy that lists the claims a pipeline needs and the signers trusted for each. Compute
that does not meet the policy is refused, with a reason.

This implements REQ-0006. It guards against mistakes, not against hostile code.

## Motivation

The registry records how well a component meets its spec. It cannot answer "may this
pipeline be used where generative AI is not allowed?", for three reasons.

1. **Evidence is not tied to the code.** `attach_stored_l1` compares the module, qualified
   name, spec version and examples hash. It does not look at the function body. Replacing
   the body of `numeric.add` with one that returns 999 still loads with stored L1 evidence
   (checked 2026-12-28). A signature over that record would have the same hole.
2. **The effect class is too coarse.** `external` covers an LLM call and any other network
   call alike.
3. **Organisations cannot admit their own functions.** Only `vongole.*` modules pass the
   import allowlist. Candidates (CIP-000A) run only under `development`.

## Detailed Description

### What this protects against

| In scope | Out of scope |
|---|---|
| Code changed after it was reviewed or tested | An author who sets out to deceive |
| A step nobody has made a claim about | Code that evades checks on purpose |
| A claim made by someone not trusted for it | A stolen signing key, beyond removing it from the policy |
| A hosted model used where policy forbids it | Containing hostile Python in-process |

Python code can replace functions, including these checks, at run time. The second column
would need separate processes and real isolation, which would be a different CIP.

### Four separate parts

| Part | Question | Owner |
|---|---|---|
| Digest | Which code is this about? | vongole |
| Claim | What is said about it, and on what basis? | Component author or reviewer |
| Signature | Who says so? | Person or organisation |
| Policy | What do we require, and whom do we trust? | Operator |

### Digest

The digest covers the source of the module that defines the function, and every
`vongole.functions.*` module it imports, directly or indirectly. The first step is the
backlog task `2026-12-28_bind-evidence-to-implementation`, which also fixes the evidence
gap above.

Imports of registry code (`vongole.registry`, `vongole.candidates`, `vongole.seeds`,
`vongole.evidence`) are not followed. Nine grain components reach those modules, and
through them almost the whole package, so following them would invalidate grain evidence on
nearly every edit.

A signed statement also covers a digest of the spec. Third-party package versions are
recorded with each claim but are not part of the digest, because they vary between
installations. A policy can require them to match, which matters mainly for `deterministic`.

### Claims

A claim has a name, a basis, a short note and a date. The initial names are:

| Claim | Meaning | Support available |
|---|---|---|
| `no-generative-ai` | Neither the function nor anything it calls uses a generative model, hosted or local | Review, helped by an import check |
| `local-only` | Inputs and outputs do not leave the machine | Review; tests with network access blocked |
| `deterministic` | Same inputs, seed and recorded environment give the same output | Repeated runs, which can disprove it but not prove it |

The basis is one of:

- `declared`: the author says so.
- `reviewed`: a named person read the code and agrees.
- `tested`: a named check ran and found no contradiction.
- `enforced`: the runtime prevents the opposite. Nothing here provides this yet; the name
  is reserved for sandboxed execution.

These are not ranked. A policy lists the bases it accepts for each claim, because a review
is better support for `no-generative-ai` and a test is better for `deterministic`.

Absence of a claim means *unknown*, never "no". Organisations can add their own claims
under a name they control, such as `example.org/approved-for-exams`.

Claims do not change the meaning of the effect class or the evidence levels.

**Import check.** A component whose digest modules import a known LLM client, such as
`openai`, is flagged if it claims `no-generative-ai`. This is a prompt for the reviewer,
not a verdict: `vongole.functions.phrases` imports `vongole.functions.llm`, so every
component in that module is flagged whether or not it calls a model. A `reviewed` claim can
override the flag if its note explains why.

### Signatures

Claims are grouped into a JSON manifest that lists each component's name, digests, claims
and recorded package versions. One signature covers the manifest.

The proposal is SSH signatures, made with `ssh-keygen -Y sign` and checked against an
`allowed_signers` file. People already have the keys and tools, it works offline, and it
adds no Python dependency. The signature namespace is specific to vongole, so a signature
made for another purpose, such as a git commit, cannot be reused.

| Alternative | Why not first |
|---|---|
| Sigstore | Good for public releases, with identities and a public log. It needs network access to sign, and the public log may reveal internal function names. Could be added as a second signature type. |
| GPG | Keys and tooling are harder to manage. |
| Our own scheme | No reason to invent one. |

Before a signature counts, the signer must be trusted for that particular claim. A good
signature from an unlisted signer is reported as untrusted, not as invalid.

### Policy

A policy is a file chosen by the operator:

```yaml
name: no-generative-ai-assessment
version: "1"
mode: enforce            # or: report
allowed_signers: allowed_signers
require:
  no-generative-ai:
    basis: [reviewed]
    signers: [reviews@example.org]
  local-only:
    basis: [reviewed, tested]
    signers: [reviews@example.org, compute@example.org]
```

- `report` runs the pipeline and lists what would have been refused. `enforce` refuses it.
- The policy is given when the engine starts, like `candidate_paths` in CIP-000A. A page
  that names a policy, or tries to relax one, is refused.
- A policy narrows what a profile allows. It never makes a candidate resolvable under
  `restricted`.
- With no policy, nothing changes.

An error should say what to do, for example: "`llm_summarise` does not meet policy
`no-generative-ai-assessment`: no `no-generative-ai` claim".

### Checking a pipeline

`check_components(names, policy)` in vongole returns a result for each name. Finding the
names in a pipeline is lynguine's job, since it owns the interface. The list must include:

- compute entries in every phase;
- functions passed as `function_args`;
- lynguine's own access functions, which declare no effect today and would fail as unknown
  until someone makes claims about them; and
- functions called from Liquid templates, if any.

Checking the whole pipeline first gives an early, complete answer. The same check when each
name is resolved catches anything the first pass missed.

The lynguine work needs its own CIP there. Its compute code is under review, so that review
should leave room for a check at the point where a function name is resolved. Phases 1 to 4
below do not depend on it.

### An organisation's own functions

An organisation can already sign claims about functions in vongole. To admit its own, the
policy names the packages it trusts:

```yaml
admit_from:
  - package: example_org_compute
    signers: [compute@example.org]
```

These components go through the same `register_component` gates (L0 and L1) and the same
shadowing checks. The import allowlist is extended only for the packages listed, and only
where a trusted signature matches the installed code. The digest follows imports within that
package. A function without a matching signature is still only a candidate.

### Run record

After a run under a policy, vongole can produce a record of the policy name and digest, each
component used with its digest, the claims relied on, and the result. It contains no inputs
or outputs. The organisation can sign it with the same tools. lynguine or referia decides
where to keep it.

### Remote functions

Remote functions are left to a later CIP. The caller cannot compute a digest of code running
elsewhere, so the claim becomes a promise by the remote operator about a named endpoint and
version. Such a claim needs its own basis, for example `operator-asserted`, so that a policy
never confuses it with a claim about inspected code. A remote function can never be
`local-only`.

## Implementation Plan

1. **Digest**: backlog task `2026-12-28_bind-evidence-to-implementation`. It completes
   CIP-0004's stored evidence and is useful without the rest of this CIP.
2. **Claims**: claim type, initial names, manifest format, spec digest and import check. Add
   claims for the seed components.
3. **Policy**: policy file, `check_components`, `report` and `enforce`, and a command that
   prints the result.
4. **Signatures**: sign and verify manifests, with trusted signers for each claim.
5. **Enforcement**: resolution hook and pipeline listing, through a lynguine CIP; operator
   flag in referia.
6. **Organisation packages**: `admit_from`.
7. **Run record**.

Until phase 4 is done, a policy that names signers must refuse to load. Otherwise it would
appear to check signatures when it does not.

## Backward Compatibility

Nothing changes unless a policy is selected. Phase 1 is the exception: stored evidence will
be refused when the code has changed, and `seeds.json` must be regenerated once.

## Testing Strategy

- Changing a function, or a helper it imports, invalidates its claims.
- A missing claim, a wrong basis, an untrusted signer and an altered manifest are each
  refused, with different messages.
- A signature made under another namespace is refused.
- A page cannot select or relax a policy.
- A policy never makes a candidate resolvable under `restricted`.
- A `deterministic` claim with basis `tested` is backed by repeated runs in separate
  processes.
- With no policy, the existing test suite passes unchanged.

## Open Questions

1. **Who reviews?** Can the author of a function also be its reviewer, or must a policy be
   able to require someone different?
2. **Expiry.** Should claims expire, or last until the code changes?
3. **Local models.** Should embeddings and classifiers built on language models count as
   generative AI? The table above says only "generative model", and organisations will
   differ. A second claim, such as `no-language-model`, may be clearer.
4. **Restricted profile.** Should `admit_from` work under `restricted`, or need a profile of
   its own? REQ-0002 currently limits `restricted` to vongole and lynguine names.

## Related Requirements

- [REQ-0006](../requirements/req0006_attested-compute-properties.md): primary
- [REQ-0001](../requirements/req0001_verified-component-admission.md): admission gates still apply
- [REQ-0002](../requirements/req0002_restricted-compute-profile.md): a policy narrows the restricted profile

## Implementation Status

- [ ] Digest
- [ ] Claims and manifest
- [ ] Policy and check
- [ ] Signatures
- [ ] Enforcement in lynguine and referia
- [ ] Organisation packages
- [ ] Run record

## References

- `vongole/evidence/__init__.py`: `attach_stored_l1`, `implementation_identity`
- `vongole/registry.py`: `Spec`, `_IMPORT_ALLOWLIST_PREFIXES`
- CIP-0004 (stored evidence), CIP-000A (candidates and operator-only settings)
- [lynguine CIP-0007 verification note](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007/verification.md):
  specifies a content hash for each implementation, and leaves signed artefacts for later
