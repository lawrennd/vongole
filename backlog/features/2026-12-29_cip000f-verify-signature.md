---
id: "2026-12-29_cip000f-verify-signature"
title: "CIP-000F: Verify a manifest's signature"
status: "Proposed"
priority: "High"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["000F"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip000f
- signing
- claims
---

# Task: CIP-000F — Verify a manifest's signature

> Implements CIP-000F phase 4 (HOW).

## Description

Check an SSH signature on a claims manifest, using `ssh-keygen` and an operator's
`allowed_signers` file. Say who signed it, or exactly why the signature does not count.

A signature means that the signer stands behind the whole manifest. It does not prove that
the authors and reviewers named in it made their claims.

## Acceptance Criteria

- [ ] The signature is beside the manifest, as `<manifest>.sig`, and covers the exact bytes
      of the file. The same bytes are verified and parsed, so the file cannot change between
      the two
- [ ] Anyone can check it by hand with `ssh-keygen -Y verify`
- [ ] These outcomes are told apart: trusted, no signature, manifest altered since signing,
      wrong namespace, signer not listed, key expired or not yet valid, signature file
      unreadable, and `ssh-keygen` missing or unable to verify
- [ ] A good signature from someone unlisted is reported as untrusted, not as invalid
- [ ] An `allowed_signers` file with a malformed line is refused, naming the line
- [ ] Wildcard identities, such as `*`, and `cert-authority` lines are refused for now
- [ ] `ssh-keygen` runs without a shell, with a time limit, and without network access
- [ ] A missing or bad signature never stops vongole loading, or `vongole claims report`

## Implementation Notes

- New module `vongole/claims/signing.py`. The namespace is `vongole-claims`.
- Tried with OpenSSH 10.3 and throwaway keys:
  - Every failure exits with status 255, so the status alone cannot say what went wrong.
    `-Y check-novalidate` separates an altered file from an unlisted signer.
  - A malformed `allowed_signers` line gives no useful message, so vongole must check the
    file itself.
  - A line for `*` makes one key valid for every identity, which would defeat naming signers.
- One signature for each manifest is enough. People who vouch for different claims keep
  separate manifests, which the policy check already accepts.
- Git must not change line endings in a signed file, so it needs a `.gitattributes` entry.
- A signature carries no trusted time. Once a key expires, everything it signed stops being
  trusted until it is signed again.
- Tests make their own keys in a temporary directory, and never use a person's.

## Related

- CIP: 000F (phase 4)
- Code: `vongole/claims/__init__.py` (`load_manifest`)

## Progress Updates

### 2026-12-29

Task created.
