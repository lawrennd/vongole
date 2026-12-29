---
id: "2026-12-29_cip000f-policy-check"
title: "CIP-000F: Check components against a policy"
status: "Completed"
priority: "High"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["000F"]
github_prs: [59]
owner: "lawrennd"
dependencies: ["2026-12-29_cip000f-policy-file"]
tags:
- backlog
- vongole
- cip000f
- policy
- claims
---

# Task: CIP-000F — Check components against a policy

> Implements CIP-000F phase 3 (HOW).

## Description

`check_components(names, policy)` says, for each name, whether it meets the policy and why
not. Anything not known to conform fails.

## Acceptance Criteria

- [x] Every name given gets a result, in order, including names that are not admitted
- [x] A component passes only if every required claim is met by at least one current claim
      that satisfies all of that requirement's settings
- [x] These failures have different messages, and each says what to do: no claim, stale
      claim, claim refused by the import check, basis not accepted, author is the reviewer,
      too old, packages differ, a candidate, and a name vongole does not know
- [x] With `independent_review`, a `reviewed` claim passes only if its author and reviewer
      differ, ignoring case and spacing. A `tested` claim still passes if the policy
      accepts that basis
- [x] A claim dated in the future fails `max_age_days`
- [x] A candidate never passes, whatever it is called
- [x] An empty list of names is an error, not a pass
- [x] Results name the claims relied on and say that they are unsigned
- [x] In `enforce` mode, `require_components(names, policy)` raises one error that lists
      every failure. In `report` mode it returns the same results without raising
- [x] Claims can come from more than one manifest, so an organisation can keep its own
      claims about vongole functions. A claim in one never hides a failure to read another
- [x] With no policy, the existing test suite passes unchanged

## Implementation Notes

- **What this does not do.** Nothing calls it when a pipeline runs, so `enforce` refuses only
  for code that calls `require_components`. Stopping a pipeline needs the check where
  lynguine resolves names, in phase 5.
- lynguine's own access functions, such as `render_liquid`, have no claims and will fail as
  unknown. The message should say that they belong to lynguine.
- Names of authors and reviewers are only text until phase 4.

## Related

- CIP: 000F (phase 3)
- Code: `vongole/claims/__init__.py` (`claim_status`), `vongole/candidates.py`

## Progress Updates

### 2026-12-29

Task created.

### 2026-12-29 (implementation)

Implemented in `vongole/claims/policy_check.py`.

- The criterion for `independent_review` first said that only a `reviewed` claim could pass.
  It now follows the CIP, where the setting applies to reviews and a test still counts if
  the policy accepts one.
- Candidates are checked first, so an admitted component of the same name cannot hide one.
- Components must already be loaded. One that is not fails as unknown.
