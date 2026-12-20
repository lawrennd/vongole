---
id: "0005"
title: "New compute can be trialled locally as a candidate before admission, and never runs under the restricted profile"
status: "Proposed"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
related_tenets:
- verified-component-registry
- tempered-verification
stakeholders:
- DODS study composers
- referia maintainers and reviewers
- DODS operators
tags:
- requirement
- registry
- admission
- candidates
- profiles
---

# REQ-0005: New compute can be trialled locally as a candidate before admission, and never runs under the restricted profile

## Description

A study author who needs a function that vongole has not admitted, such as
a figure builder, can write it in their own project and call it from YAML
while developing. Such a function is a *candidate*. It is visibly
distinct from admitted compute, it is only reachable when the operator
has opted in to a less secure profile, and it has a clear route to
admission. The route is to move it into vongole, add evidence, and admit
it under the same name, so YAML does not change.

The restricted profile is unaffected. Under it, a candidate name fails
closed exactly as an unknown name does.

**Why this matters**: Today the only choice is to admit a function into
vongole before any page can use it, or to stub it. Study pages then
break (for example `04_grain`, whose figure builders are stubs) or carry
names that do not exist. The verified-component-registry tenet asks for
admission to be deliberate. Tempered verification asks for evidence that
is raised over time rather than demanded up front. A staged candidate
satisfies both.

**Who benefits**: Study authors, who can iterate without waiting on a
vongole release. Reviewers, who see exactly which callables are
unverified. Operators, who keep a secure mode that candidates cannot
enter.

## Acceptance Criteria

- [ ] A function defined outside the vongole package can be declared as a candidate with the same spec shape (inputs, outputs, effect class) as an admitted component
- [ ] Candidates resolve only when the operator selects a non-restricted profile and names where candidates may be loaded from; a page cannot opt itself in
- [ ] Under the restricted profile, calling a candidate name fails closed with an error that says it is a candidate and is not admitted
- [ ] A candidate cannot shadow an admitted vongole name or a lynguine access name
- [ ] The interface makes it visible to a reviewer when a page used candidate compute
- [ ] Promoting a candidate to admitted keeps the YAML-callable name and requires the usual L0/L1 evidence
- [ ] Operators can list the candidates in play, with their origin and what promotion still needs

## Notes

Extends REQ-0001 (admission) and REQ-0002 (restricted profile) without
weakening either. A candidate is not a low evidence level: evidence
measures verification, while candidacy describes where the code lives
and who reviewed it.

## References

- **Related Tenets**: `verified-component-registry`, `tempered-verification`
- **Related Requirements**: REQ-0001, REQ-0002

## Progress Updates

### 2026-12-20

Requirement created (Proposed). Prompted by dods-pub-dialogue `04_grain`,
which needs grain figure builders that vongole currently stubs.
