---
id: "2026-12-29_cip000f-policy-file"
title: "CIP-000F: Policy file"
status: "Completed"
priority: "High"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["000F"]
github_prs: [59]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- vongole
- cip000f
- policy
---

# Task: CIP-000F — Policy file

> Implements CIP-000F phase 3 (HOW).

## Description

Read an operator's policy from a TOML file: which claims are required, which bases are accepted
for each, and whether a failure is reported or refused. A mistake in the file must stop it
loading, because a setting that is silently ignored would weaken the policy.

## Acceptance Criteria

- [x] A policy has a name, a version, a mode (`report` or `enforce`) and at least one
      required claim
- [x] Each required claim lists the bases it accepts. An empty list, an unknown basis and
      `enforced` are refused
- [x] Claim names follow the same rules as in the manifest, so `example.org/...` works and a
      misspelt `no-genertive-ai` is refused
- [x] `independent_review` (default false) and `max_age_days` (a positive whole number) can
      be set for each claim
- [x] `match_packages` (default false) can be set for each claim, and requires the recorded
      package versions to equal those installed, apart from vongole's own version
- [x] Unknown settings and repeated keys are refused, and the message names them
- [x] A policy that names `signers` or `allowed_signers` is refused, with a message that
      signatures are not checked yet. So is one with `admit_from`
- [x] The policy has a digest, for the later run record

## Implementation Notes

- New module `vongole/claims/policy.py`, with a frozen `Policy`.
- The format is TOML (CIP-000F, decision 5), read with `tomllib`, which refuses repeated
  keys itself.
- A claim name with a domain must be quoted. Unquoted, TOML refuses the slash, so the error
  should suggest quotes.
- The policy is a file path given by the operator. Nothing here reads one from a page.

## Related

- CIP: 000F (phase 3)
- Code: `vongole/claims/__init__.py`

## Progress Updates

### 2026-12-29

Task created.

### 2026-12-29 (implementation)

Implemented in `vongole/claims/policy.py`.

- `match_packages` ignores vongole's own version. The digest covers vongole's code, and
  otherwise every release would fail claims about code that had not changed.
- `independent_review` is refused where it would do nothing: if the policy does not accept
  `reviewed`, or if it also accepts `declared`.
- The digest covers the settings, not the file's layout or comments.
