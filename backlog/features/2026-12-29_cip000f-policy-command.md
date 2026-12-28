---
id: "2026-12-29_cip000f-policy-command"
title: "CIP-000F: Command to check a policy"
status: "Proposed"
priority: "Medium"
created: "2026-12-29"
last_updated: "2026-12-29"
category: "features"
related_cips: ["000F"]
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

- [ ] Prints one line for each name, with the reason for each failure, then totals
- [ ] `--all` checks every admitted component, to show what a policy would allow
- [ ] Exit status is 0 if all pass, 1 if any fail under `enforce`, and 2 if the policy or a
      manifest cannot be read. Under `report`, failures are printed and the status is 0
- [ ] `--manifest` can be repeated, and `--json` gives output that a script can read
- [ ] The output says that the claims are unsigned
- [ ] Works from a built wheel
- [ ] The README has a short example policy, and says that no pipeline is stopped yet

## Implementation Notes

- Names are typed in or passed by a script. Reading them from a pipeline's configuration is
  lynguine's job (phase 5).

## Related

- CIP: 000F (phase 3)
- Code: `vongole/__main__.py`

## Progress Updates

### 2026-12-29

Task created.
