---
id: "0006"
title: "An organisation can check that a pipeline's compute has the properties it requires"
status: "In Progress"
priority: "Medium"
created: "2026-12-28"
last_updated: "2026-12-28"
related_tenets:
- verified-component-registry
- tempered-verification
- extend-lynguine-dont-fork
stakeholders:
- Organisations running assessment pipelines
- Study authors and reviewers
- vongole, lynguine and referia maintainers
tags:
- requirement
- registry
- claims
- signing
- policy
---

# REQ-0006: An organisation can check that a pipeline's compute has the properties it requires

## Description

An organisation can state which properties its pipelines need, such as "uses no
generative AI", "runs locally" or "is deterministic", and whom it trusts to vouch for
them. Before a pipeline runs, it can find out whether every compute step has those
properties, vouched for by someone it trusts, for the code that is actually installed.

A property is a *claim*. A signature shows who made the claim and that neither the claim
nor the code has changed since. It does not show that the claim is true, so each claim
also says how it was established. An organisation can vouch for its own functions as well
as relying on claims made by others.

The aim is to guard against **mistakes**: a function changed after review, a step nobody
checked, or a hosted model used where policy rules it out. Protecting against someone who
deliberately writes hostile code is out of scope.

**Why this matters**: The verified-component-registry tenet makes admission deliberate and
evidence-based. Today that evidence covers whether a function behaves as specified, not
whether it is acceptable in a given setting. Tempered verification applies here too: a
claim can start as a declaration and gain stronger support later.

**Who benefits**: Organisations that must show their pipelines meet a constraint.
Reviewers, who can see what was claimed, by whom and on what basis. Study authors, who
learn that a step is unsuitable before running it.

## Acceptance Criteria

- [ ] A component can carry claims about its properties, and each claim says how it was established
- [ ] A claim stops applying when the code it describes changes
- [ ] A claim can be signed, and a reader can tell who signed it
- [ ] An organisation can state the properties it requires and whom it trusts for each one
- [ ] An organisation can vouch for its own functions without a vongole release
- [ ] A pipeline can be checked before it runs, and the result names each step that fails and why
- [ ] A step with a missing or unknown claim fails the check; it is never assumed to conform
- [ ] Only the operator can choose or relax the policy; a page cannot
- [ ] A completed run can be shown to have met a named policy
- [ ] With no policy selected, existing pipelines behave as they do now

## Notes

- Claims are separate from evidence levels. L0 to L4 say how well a component meets its
  spec. A fully verified component may still be unsuitable for a policy, and a suitable
  one may be lightly verified.
- Claims are separate from the effect class. `external` covers any network or
  non-deterministic service, so it does not say whether generative AI is involved.
- Claims about a remote function describe code the caller cannot inspect. They are
  promises by whoever runs it, and should be shown as such.

## References

- **Related Tenets**: `verified-component-registry`, `tempered-verification`, `extend-lynguine-dont-fork`
- **Related requirements**: REQ-0001 (admission), REQ-0002 (restricted profile), REQ-0005 (candidates)
- **External**: [lynguine CIP-0007 verification note](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007/verification.md), which left signed release artefacts as a later option

## Progress Updates

### 2026-12-28

Requirement created (Proposed), with CIP-000F.

### 2026-12-28 (work started)

Status → In Progress. CIP-000F is accepted, and its phase 1 is done.
