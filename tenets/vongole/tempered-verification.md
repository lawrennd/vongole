---
id: "tempered-verification"
title: "Tempered Verification"
created: "2026-12-05"
last_updated: "2026-12-05"
version: "0.1"
status: "Active"
last_reviewed: "2026-12-05"
review_frequency: "Quarterly"
tags:
- tenet
- verification
- evidence
- gates
---

# Project Tenet: Tempered Verification

## Description

Verification for admitted components tightens over time. Early admissions may carry light evidence (spec + basic properties). Stronger gates — static checks, differential testing, and eventually generation from verified source — replace weaker evidence without changing the stable component identity or the YAML that calls it. Ceremony must not block useful work; tempering must not stall at “good enough forever.”

## Quote

*"Tighten the gate; keep the name"*

## Examples

- Seed a component at L0/L1 so studies can call it, then raise the gate version and back-fill evidence
- Keep a Python reference implementation as oracle while a verified wrap is differential-tested against it
- Retire an old gate version once a stronger one is mandatory for new admissions

## Counter-examples

- Refusing every seed until Lean proofs exist for all effect classes
- Changing YAML-callable names whenever evidence level increases
- Treating L0 admission as the permanent end state with no gate lifecycle

## Conflicts

- Shipping speed vs assurance — resolve by versioned gates and explicit effect classes (pure vs external), not by a single purity rule
