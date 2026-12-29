---
id: "2026-12-29_cip000f-sign-own-manifest"
title: "CIP-000F: Sign vongole's own claims"
status: "Proposed"
priority: "Medium"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["000F"]
owner: "lawrennd"
dependencies: ["2026-12-29_cip000f-sign-command", "2026-12-29_cip000f-policy-signers"]
tags:
- backlog
- vongole
- cip000f
- signing
- release
---

# Task: CIP-000F — Sign vongole's own claims

> Implements CIP-000F phase 4 (HOW).

## Description

Sign the manifest that vongole ships, and publish the public key so that others can choose
to trust it. Neil does the signing: his key and passphrase are used by nobody else.

## Acceptance Criteria

- [ ] Neil has read the claims and signed the manifest himself
- [ ] The signature is in the built wheel, and checks out from an installed copy
- [ ] The README gives the line to copy into an `allowed_signers` file, and says to confirm
      the key's fingerprint from a second place
- [ ] CI fails if a signature is present but does not match the manifest. A manifest with no
      signature passes, so that others can still change claims in a pull request
- [ ] A release whose manifest is unsigned gives a warning
- [ ] The CIP says how to replace the key if it is lost or stolen

## Implementation Notes

- **To decide: identity.** The signer's name in `allowed_signers` is public. It can be a
  personal address or one for the project. It is a label and does not need to receive mail.
- **To decide: key.** A key used only for this is proposed, so that replacing it affects
  nothing else.
- A key shipped only inside the package proves little, because whoever can change the
  manifest can change the key too.

## Related

- CIP: 000F (phase 4)
- Code: `vongole/claims/manifest.json`, `pyproject.toml`

## Progress Updates

### 2026-12-29

Task created.
