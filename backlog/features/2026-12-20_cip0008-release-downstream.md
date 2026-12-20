---
id: "2026-12-20_cip0008-release-downstream"
title: "CIP-0008: Release 0.1.0a10 and update dialogue studies"
status: "Proposed"
priority: "Medium"
created: "2026-12-20"
last_updated: "2026-12-20"
category: "features"
related_cips: ["0008"]
owner: "lawrennd"
dependencies:
- "2026-12-20_cip0008-admission-evidence"
- "2026-12-20_cip0008-tests"
tags:
- backlog
- features
- vongole
- cip0008
- release
- downstream
---

# Task: Release 0.1.0a10 and downstream updates

> Implements steps 4 and 5 of CIP-0008 (HOW). The downstream edits are outside vongole.

## Description

1. Release `0.1.0a10` (sync `__version__` with `pyproject.toml`, as in 0.1.0a9) and install into both dialogue venvs.
2. Rewrite dods-pub-dialogue `02_embed.md` to use `merge_phrase_lists` then `llm_embed_extraction_phrases`, with the `explode` / `pack` output from the CIP.
3. Re-check dods-ai-dialogue `02_embed.md` against the new contract.
4. Raise the question of retiring referia's `embed.py` copy as a referia CIP; do not decide it here.

## Acceptance Criteria

- [ ] `0.1.0a10` released and installed in both venvs
- [ ] pub-dialogue embeds one row through the web UI under `restricted`; `phrases.yml` row count equals that row's phrase count and `records.parquet` packs it
- [ ] ai-dialogue `02_embed.md` still works
- [ ] Referia follow-up recorded

## Related

- CIP: 0008
- Downstream: dods-pub-dialogue, dods-ai-dialogue, referia

## Progress Updates

### 2026-12-20

Task created from accepted CIP-0008. Status Proposed until functions, admission and tests are done.
