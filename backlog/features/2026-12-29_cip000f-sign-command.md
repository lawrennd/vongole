---
id: "2026-12-29_cip000f-sign-command"
title: "CIP-000F: Commands to sign and verify a manifest"
status: "Completed"
priority: "High"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["000F"]
github_prs: [60]
owner: "lawrennd"
dependencies: ["2026-12-29_cip000f-verify-signature"]
tags:
- backlog
- vongole
- cip000f
- signing
- cli
---

# Task: CIP-000F — Commands to sign and verify a manifest

> Implements CIP-000F phase 4 (HOW).

## Description

`vongole claims sign --key KEY` signs a manifest, and `vongole claims verify` checks one.

## Acceptance Criteria

- [x] `sign` first prints the number of claims, and how many are current, stale or refused.
      It will not sign if any are stale or refused, or if the manifest is malformed
- [x] `sign` works with a key file or a key held in `ssh-agent`. vongole never reads the
      private key or passphrase: `ssh-keygen` asks for it
- [x] After signing, `sign` checks the new signature against the file, and only then replaces
      the old one
- [x] `verify --allowed-signers FILE --signer NAME` reports the outcome. It exits with 0 if
      trusted, 1 if not, and 2 if it could not check
- [x] Any command that changes a manifest removes its signature and says so, so that the
      manifest becomes unsigned instead of appearing tampered with
- [x] `--manifest` works as it does in the other `claims` commands
- [x] The README explains how to sign, how to check, and what a signature does not show

## Implementation Notes

- If `<manifest>.sig` exists and nobody answers its prompt, `ssh-keygen -Y sign` leaves the
  old signature in place and still exits with 0. Sign to a temporary file instead.
- Commands that change a manifest today are `reaffirm` and `check-determinism --record-by`.

## Related

- CIP: 000F (phase 4)
- Code: `vongole/__main__.py`, `vongole/claims/__init__.py` (`write_manifest`)

## Progress Updates

### 2026-12-29

Task created.

### 2026-12-29 (implementation)

Implemented in `vongole/__main__.py`, with `sign_manifest` in `vongole/claims/signing.py`.

- The bytes signed are those that were read and counted. If the file changes meanwhile, the
  new signature is not kept.
- `write_manifest` removes the signature, so any future command that changes claims does so
  too. If the claims have not changed, the file and its signature are left alone.
