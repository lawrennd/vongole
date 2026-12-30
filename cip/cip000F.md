---
author: "Neil D. Lawrence"
created: "2026-12-28"
id: "000F"
last_updated: "2026-12-29"
status: "In Progress"
branch: "cip000F-signed-claims"
compressed: false
related_requirements: ["0006", "0001", "0002"]
related_cips: ["0004", "000A"]
github_prs: [55, 56, 57, 59, 60]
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
- [x] Accepted - Approved, ready to start work
- [x] In Progress - Actively being implemented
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

1. **Evidence was not tied to the code.** When this CIP was written, a function could be
   rewritten and still load with its stored L1 evidence. A signature over that record would
   have had the same hole. Phase 1 has fixed this.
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
`vongole.functions.*` module it imports, directly or indirectly. This is in place, in
`vongole/evidence/digest.py`, and stored evidence already uses it.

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
| `no-generative-ai` | Neither the function nor anything it calls has a model, hosted or local, generate text or other content (see below) | Review, helped by an import check |
| `local-only` | Inputs and outputs do not leave the machine | Review; tests with network access blocked |
| `deterministic` | Same inputs, seed and recorded environment give the same output | Repeated runs, which can disprove it but not prove it |

**What counts as generative AI.** A function uses generative AI if it, or anything it calls,
has a model generate text or other content, even if that content is only used internally.
The test is how the function works, not what it is for:

| Function | How it works | Generative? |
|---|---|---|
| `llm_embed`, `llm_embed_extraction_phrases` | Text in, numbers out | No |
| A trained classifier that outputs scores | Fixed labels, no generated content | No |
| `llm_classify` | Asks a chat model to reply with a category, and returns the reply | Yes |

So embeddings and score-based classifiers built on language models can carry the claim. It
does not say that a function makes no automated judgement: a classifier that grades essays
generates nothing, but does stand in for a person's judgement. An organisation that objects
to that needs a claim of its own. Nor does it say that data stays on the machine. Hosted
embeddings can be `no-generative-ai` but not `local-only`.

The basis is one of:

- `declared`: the author says so.
- `reviewed`: a named person read the code and agrees. The claim records both the author
  and the reviewer, who may be the same person.
- `tested`: a named check ran and found no contradiction.
- `enforced`: the runtime prevents the opposite. Nothing here provides this yet; the name
  is reserved for sandboxed execution.

These are not ranked. A policy lists the bases it accepts for each claim, because a review
is better support for `no-generative-ai` and a test is better for `deterministic`.

Absence of a claim means *unknown*, never "no". Organisations can add their own claims
under a name they control, such as `example.org/approved-for-exams`.

Claims do not change the meaning of the effect class or the evidence levels.

A claim that relies on evidence must say no more than the evidence does. The L2 gate
`mppca-core-properties` checks the MPPCA core that `subject_grain_seed_fit`,
`subject_grain_propose_split` and `subject_grain_fit` call. It does not check those three
components themselves, so a claim resting on it can cover only the core.

**When the code changes.** A claim whose digests no longer match is *stale* and counts as
unknown. Unlike stale evidence, it does not stop the component loading, because with no
policy nothing depends on it. Regenerating evidence does not renew claims: a machine can
rerun a check, but a claim is a person's statement about particular code. Someone has to
renew each one by name.

**What a claim does not cover.** The digest covers vongole's own source, so a claim cannot
detect a change in a package that the component calls. `segment_dialogue_units` and
`named_store_status` call lynguine, and their notes must say so. Several components also
accept a callable from the caller, such as `complete=` or `segment=`. A claim describes the
default behaviour, not what is passed in.

**Import check.** A component whose digest modules import a known LLM client, such as
`openai`, is flagged if it claims `no-generative-ai`. This is a prompt for the reviewer,
not a verdict, because an import does not show which calls are made. `llm_embed` uses the
same client as `llm_complete` but generates nothing, and every component in
`vongole.functions.phrases` is flagged because that module imports `vongole.functions.llm`.
A `reviewed` claim can override the flag if its note explains why.

### Signatures

Claims are grouped by component in a JSON manifest. Each claim holds its own digests and
package versions, so adding a claim does not refresh older ones. One signature covers the
manifest.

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

The signature covers the exact bytes of the file and is kept beside it, as
`<manifest>.sig`, so anyone can check it with `ssh-keygen`. It means that the signer stands
behind the whole manifest. It does not prove that the authors and reviewers named there
made their claims. People who vouch for different claims keep separate manifests. Changing
a manifest's claims removes its signature.

`allowed_signers` must list plain identities. Wildcards are refused, because a line for `*`
would let one key sign as anyone.

### Policy

A policy is a TOML file chosen by the operator:

```toml
name = "no-generative-ai-assessment"
version = "1"
mode = "enforce"            # or "report"
allowed_signers = "allowed_signers"

[require.no-generative-ai]
basis = ["reviewed"]
signers = ["reviews@example.org"]

[require.local-only]
basis = ["reviewed", "tested"]
signers = ["reviews@example.org", "compute@example.org"]
```

A claim name that contains a domain needs quotes:
`[require."example.org/approved-for-exams"]`.

- `report` runs the pipeline and lists what would have been refused. `enforce` refuses it.
- The policy is given when the engine starts, like `candidate_paths` in CIP-000A. A page
  that names a policy, or tries to relax one, is refused.
- A policy narrows what a profile allows. It never makes a candidate resolvable under
  `restricted`.
- With no policy, nothing changes.

Two further settings are optional for each required claim:

- `independent_review = true` accepts a `reviewed` claim only if the author and reviewer are
  different people. The default is false, since small teams may have nobody else.
- `max_age_days` refuses claims older than this. By default a claim lasts until the code it
  covers changes. An age limit is useful where behaviour can change without the code
  changing, as with a hosted model.

An error should say what to do, for example: "`llm_summarise` does not meet policy
`no-generative-ai-assessment`: no `no-generative-ai` claim".

### Checking a pipeline

`check_components(names, policy)` in vongole returns a result for each name. Finding the
names in a pipeline is lynguine's job, since it owns the interface. The list must include:

- compute entries in every phase;
- functions passed as `function_args`;
- lynguine's own access functions, which fail every policy until they are registered (see
  below); and
- functions called from Liquid templates, if any.

Checking the whole pipeline first gives an early, complete answer. The same check when each
name is resolved catches anything the first pass missed.

The lynguine work has its own CIP there, CIP-0044. Its compute code is under review, so that
review should leave room for a check at the point where a function name is resolved. Phases 1
to 4 below do not depend on it.

### lynguine's own functions

lynguine has nine functions of its own to register, such as `render_liquid` and
`document_segment`. They stay there because most need its file readers and its limits on which
folders may be read (lynguine CIP-0007 and CIP-0044 give the reasons for each).

It has a tenth, `today`, which is being retired and will not be registered. lynguine CIP-0044 now
says that its compute functions depend only on their input, and `today` reads the clock. The
application gives each run a date instead. Until `today` is removed, it fails every policy.

Where a function lives should not decide what is asked of it. Today it does. These functions have no
spec, effect or evidence, because vongole only accepts functions from its own package. They are
available under `restricted` all the same, and a run cannot record the evidence behind them.

lynguine will register them with vongole, to the same standard as any other component: a spec
with an effect, L0 and L1 evidence, and claims. lynguine already depends on vongole, and vongole
still does not import lynguine (REQ-0004).

- **A separate way in.** Only functions defined in the `lynguine` package, under a name in the
  access namespace, can use it. vongole's own import allowlist does not change. No signature or
  operator setting is needed, because lynguine is already the engine that runs everything.
  Other packages wait for `admit_from`.
- **lynguine keeps its own records.** Its specs, stored evidence and claims manifest are in
  lynguine, next to the code. The manifest has its own signature.
- **The names stay reserved.** Nothing else can be admitted under them.
- **The digest follows imports within lynguine.** It must also cover data files that change what
  a function does, such as the YAML files that say how to split a document. Finding imports
  alone would miss them. A caller can also supply a strategy file, and as with a callable passed
  by the caller, a claim does not cover it.
- **The other gates are unchanged.** A function that takes the engine, or is a bound method, is
  still refused. `render_liquid` needs a small change in lynguine to meet this.
- **Evidence for functions that read files** uses small example files. The evidence includes a
  digest of their contents, not only their names.
- **Out-of-date evidence does not stop these functions running.** lynguine logs a warning, the
  function counts as having no L1 evidence, and it fails any policy. vongole refuses its own
  components in this case. Doing the same here would let an edit to lynguine stop every flow
  that uses `render_liquid`, even with no policy. A lynguine test fails instead, so a release cannot go
  out with stale evidence.

### An organisation's own functions

An organisation can already sign claims about functions in vongole. To admit its own, the
policy names the packages it trusts:

```toml
[[admit_from]]
package = "example_org_compute"
signers = ["compute@example.org"]
```

These components go through the same `register_component` gates (L0 and L1) and the same
shadowing checks. The import allowlist is extended only for the packages listed, and only
where a trusted signature matches the installed code. The digest follows imports within that
package. A function without a matching signature is still only a candidate.

These functions run under a new profile, `organisation`, which allows everything
`restricted` does plus the packages in `admit_from`. Like `development`, only the operator
can select it. A policy with `admit_from` under any other profile is refused when it loads.
`restricted` keeps its present meaning (REQ-0002): vongole and lynguine names only.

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

1. **Digest** (done, GitHub PR 55): backlog task `2026-12-28_bind-evidence-to-implementation`.
   It completes CIP-0004's stored evidence and is useful without the rest of this CIP. The
   related task `2026-12-28_l2-recorded-without-running-checks` (GitHub PR 56) makes L2
   evidence depend on its checks passing.
2. **Claims** (done): claim type, initial names, manifest format, spec digest and import check. Add
   claims for the seed components.
3. **Policy** (done): policy file, `check_components`, `report` and `enforce`, and a command
   that prints the result. It checks the names it is given. Nothing stops a pipeline until
   phase 5.
4. **Signatures**: sign and verify manifests, with trusted signers for each claim (done).
   Sign vongole's own manifest.
5. **Enforcement**:
   - in vongole, let lynguine register its own functions, with digests that cover lynguine's
     source and data files;
   - in lynguine, through its CIP-0044, register its nine functions, list the functions in a
     pipeline, and check each name when it is resolved;
   - in referia, an operator flag.
6. **Organisation packages**: `admit_from` and the `organisation` profile.
7. **Run record**.

A policy that names signers must do so for every claim it requires. Otherwise it would
appear to check signatures when, for some claims, it does not.

## Backward Compatibility

Nothing changes unless a policy is selected. Phase 1 is the exception: stored evidence will
be refused when the code has changed, and must then be regenerated.

## Testing Strategy

- Changing a function, or a helper it imports, invalidates its claims.
- A missing claim, a wrong basis, an untrusted signer and an altered manifest are each
  refused, with different messages.
- A signature made under another namespace is refused.
- A page cannot select or relax a policy.
- A policy never makes a candidate resolvable under `restricted`.
- lynguine can register a function of its own under a reserved name. A function from any other
  package is refused, and so is a lynguine function under a name that is not reserved.
- Changing a lynguine module, or a data file that a function uses, makes its claims stale.
- A lynguine function with stale evidence still runs, but fails a policy.
- vongole still installs and imports without lynguine.
- An organisation's own functions resolve under `organisation` and not under `restricted`.
- `independent_review` refuses a claim whose author is its reviewer, and `max_age_days`
  refuses one that is too old.
- A `deterministic` claim with basis `tested` is backed by repeated runs in separate
  processes.
- With no policy, the existing test suite passes unchanged.

## Decisions

The first four were settled on 2026-12-28, with reasons in the sections above. The fifth and
sixth were settled on 2026-12-29.

1. **Who reviews?** An author may review their own function. Both names are recorded, and a
   policy can require two different people.
2. **Expiry.** Claims last until the code changes, unless a policy sets a maximum age.
3. **Embeddings and classifiers.** They are not generative AI unless a model generates
   content along the way.
4. **Organisation functions.** They run under their own `organisation` profile, so
   `restricted` is unchanged.
5. **Policy file format.** TOML. Python reads it without a new dependency, and it refuses
   repeated settings. YAML would match lynguine's files, but would add PyYAML to a package
   that requires only numpy, and its usual reader accepts repeated settings silently.
6. **lynguine's own functions.** They stay in lynguine, but are registered with
   vongole to the same standard as its own components. The alternatives were to move them into
   vongole, which would need lynguine's file readers, or to add claims only, which would leave
   them without a spec or evidence. `today` was left out on 2026-12-30, because lynguine is
   retiring it.

## Related Requirements

- [REQ-0006](../requirements/req0006_attested-compute-properties.md): primary
- [REQ-0001](../requirements/req0001_verified-component-admission.md): admission gates still apply
- [REQ-0002](../requirements/req0002_restricted-compute-profile.md): a policy narrows the restricted profile

## Implementation Status

- [x] Digest
- [x] Claims and manifest
- [x] Policy and check
- [ ] Signatures
- [x] A way for lynguine to register its own functions (`vongole/access.py`)
- [ ] Enforcement in lynguine and referia
- [ ] Organisation packages and profile
- [ ] Run record

## References

- `vongole/evidence/__init__.py`: `attach_stored_l1`
- `vongole/evidence/digest.py`: `implementation_digest`
- `vongole/evidence/mppca_core.py`: the checks behind the L2 gate
- `vongole/functions/llm.py`: `llm_embed`, `llm_classify`
- `vongole/registry.py`: `Spec`, `_IMPORT_ALLOWLIST_PREFIXES`
- [lynguine CIP-0044](https://github.com/lawrennd/lynguine/blob/main/cip/cip0044.md): the
  lynguine part of phase 5
- CIP-0004 (stored evidence), CIP-000A (candidates and operator-only settings)
- [lynguine CIP-0007 verification note](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007/verification.md):
  specifies a content hash for each implementation, and leaves signed artefacts for later
