---
id: "2026-12-29_cip000f-policy-signers"
title: "CIP-000F: Trusted signers in a policy"
status: "Proposed"
priority: "High"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["000F"]
owner: "lawrennd"
dependencies: ["2026-12-29_cip000f-verify-signature"]
tags:
- backlog
- vongole
- cip000f
- signing
- policy
---

# Task: CIP-000F — Trusted signers in a policy

> Implements CIP-000F phase 4 (HOW).

## Description

Let a policy name an `allowed_signers` file, and the signers it trusts for each required
claim. Such a policy is refused today.

## Acceptance Criteria

- [ ] A claim counts only if its manifest has a valid signature from a signer listed for that
      claim. A signer trusted for one claim is not trusted for another
- [ ] If `allowed_signers` is given, every required claim must list `signers`, and the
      reverse. A half-signed policy is refused when it loads
- [ ] An empty `signers` list is refused, as is a signer who is not in `allowed_signers`
- [ ] `allowed_signers` is found relative to the policy file
- [ ] The policy's digest covers the contents of `allowed_signers`, since changing it changes
      whom the policy trusts
- [ ] Failures say which it was: unsigned, altered, untrusted signer, or signer not trusted
      for this claim
- [ ] Results, `--json` and the closing line say who signed the claims relied on
- [ ] If signatures cannot be checked at all, the command exits with 2, and
      `require_components` raises, even in `report` mode
- [ ] A policy that names no signers works as it does now, and still says that the claims are
      unsigned
- [ ] `admit_from` is still refused (phase 6)

## Implementation Notes

- `check_components` takes manifests as plain mappings, which have no signature. It needs a
  form that keeps a manifest's claims and its signature result together.
- `independent_review` still compares names as text. A signature does not confirm them.

## Related

- CIP: 000F (phase 4)
- Code: `vongole/claims/policy.py`, `vongole/claims/policy_check.py`

## Progress Updates

### 2026-12-29

Task created.
