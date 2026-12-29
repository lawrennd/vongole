---
id: "2026-12-29_cip000f-policy-command"
title: "CIP-000F: Command to check a policy"
status: "Completed"
priority: "Medium"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["000F"]
github_prs: [59]
owner: "lawrennd"
dependencies: ["2026-12-29_cip000f-policy-check"]
tags:
- backlog
- vongole
- cip000f
- policy
- cli
---

# Task: CIP-000F — Command to check a policy

> Implements CIP-000F phase 3 (HOW).

## Description

`vongole policy check --policy FILE NAME...` prints which components meet a policy, and why
the others do not.

## Acceptance Criteria

- [x] Prints one line for each name, with the reason for each failure, then totals
- [x] `--all` checks every admitted component, to show what a policy would allow
- [x] Exit status is 0 if all pass, 1 if any fail under `enforce`, and 2 if the policy or a
      manifest cannot be read. Under `report`, failures are printed and the status is 0
- [x] `--manifest` can be repeated, and `--json` gives output that a script can read
- [x] The output says that the claims are unsigned
- [x] Works from a built wheel
- [x] The README has a short example policy, and says that no pipeline is stopped yet

## Implementation Notes

- Names are typed in or passed by a script. Reading them from a pipeline's configuration is
  lynguine's job (phase 5).

## Related

- CIP: 000F (phase 3)
- Code: `vongole/__main__.py`

## Progress Updates

### 2026-12-29

Task created.

### 2026-12-29 (implementation)

Implemented in `vongole/__main__.py`.

- Naming a manifest replaces vongole's own, as in the `claims` commands. Adding
  `--manifest vongole` uses both.
- The command does not load candidates, so it reports them as unknown names. They still
  fail.
