---
id: "2026-12-20_cip000b-audit-nan-handling"
title: "CIP-000B: Audit functions that handle NaN or None themselves"
status: "Ready"
priority: "High"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["000B"]
owner: "lawrennd"
dependencies: []
tags:
- backlog
- features
- vongole
- cip000b
- audit
---

# Task: Audit NaN handling before adding the missing-value wrapper

> Implements step 1 of CIP-000B (HOW). The wrapper changes what the engine passes for missing values, so find what depends on the old behaviour first.

## Description

Scan `vongole/functions/` for admitted functions where a scalar `Spec.inputs` entry (`int`, `float`, `bool`) has a default and the body:

- checks NaN or `None` itself (`value != value`, `math.isnan`, `pd.isna`, `is None`), or
- converts the value without a guard (`int(x)`, `float(x)`), as `subject_vq_fit` does at `vq.py:100`.

Also list scalar-typed inputs that have **no** default, since the wrapper leaves those untouched.

## Acceptance Criteria

- [ ] A table of affected functions in this task's Progress Updates: name, parameter, current handling, behaviour after the wrapper
- [ ] Each function whose behaviour changes is marked "default is the intended meaning" or flagged for a decision
- [ ] Unguarded conversions found are listed as the cases the wrapper fixes
- [ ] No code changes in this task

## Related

- CIP: 000B

## Progress Updates

### 2026-12-20

Task created from accepted CIP-000B.
