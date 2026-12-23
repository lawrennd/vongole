---
id: "2026-12-23_cip0034-vongole-shared-openai-client"
title: "Reuse one thread-safe OpenAI client in llm helpers"
status: "Ready"
priority: "Medium"
created: "2026-12-23"
last_updated: "2026-12-23"
category: "features"
related_cips: []
owner: "Neil D. Lawrence"
dependencies: []
tags:
- backlog
- llm
- concurrency
---

# Task: Reuse one thread-safe `OpenAI` client in `vongole.functions.llm`

> Supports referia CIP-002B (concurrent populate-all).

## Description

`_default_complete` and `llm_embed` in `vongole/functions/llm.py` build a new
`OpenAI()` client, and with it a new `httpx.Client`, on every call. Under
sequential use this costs a TLS handshake per call. Under a thread pool it also
risks leaving many open sockets across tens of thousands of calls. Share one
client per process, created under a lock.

## Acceptance Criteria

- [ ] A module-level accessor returns one cached client, created under a
      `threading.Lock`.
- [ ] The cache key covers the settings that change the client (API key and
      base URL), so a changed key gets a new client.
- [ ] `_default_complete` and `llm_embed` use the accessor.
- [ ] Injected `complete=` and `embed=` callables are untouched.
- [ ] A test creates the client from 8 threads and asserts one construction.
- [ ] A test shows a changed `OPENAI_API_KEY` yields a new client.
- [ ] `poetry run pytest` passes without network access.

## Implementation Notes

- Tests patch `openai.OpenAI`; do not call the network.
- Keep the import of `openai` lazy, as now, so `vongole[llm]` stays optional.

## Related

- Referia CIP-002B
- Sibling task: `2026-12-23_cip0034-vongole-emit-effect`

## Progress Updates

### 2026-12-23
Task created with Ready status.
