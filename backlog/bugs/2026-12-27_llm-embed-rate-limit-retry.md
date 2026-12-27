---
id: "2026-12-27_llm-embed-rate-limit-retry"
title: "Embedding fails on rate limits, and concurrent rows repeat the prefetch"
status: "Completed"
priority: "Medium"
created: "2026-12-27"
last_updated: "2026-12-27"
category: "bugs"
related_cips: ["0008"]
owner: "Neil Lawrence"
dependencies: []
tags:
- backlog
- llm
- concurrency
---

# Task: Retry transient `llm_embed` errors and prefetch once

> **Note**: Backlog tasks are DOING the work defined in CIPs (HOW).

## Description

Two faults show up when rows are embedded concurrently with the bulk prefetch
from CIP-0008:

- Several rows start before the first prefetch has finished, and each one embeds
  the same columns. This multiplies the tokens sent in one burst.
- OpenAI then returns 429 for tokens per minute. The client's two short retries
  fall in the same window, so the error reaches the caller and the row fails.

## Acceptance Criteria

- [x] Concurrent rows send each prefetch text once.
- [x] The default `llm_embed` retries rate limits, timeouts, connection errors
      and server errors with backoff, and honours `Retry-After`.
- [x] Exhausted quota (`insufficient_quota`) fails at once, since waiting does
      not help.
- [x] The OpenAI client's own retries are off for this call, so attempts do not
      multiply.
- [x] An injected `embed` callable is not retried.
- [x] Each of these has a test that needs no network.

## Implementation Notes

- With the client's retries off, the loop must also cover what the client would
  have retried: status 408, 409 and 5xx.
- `max_retries` is set through `client.with_options`, which keeps the shared
  connection pool.
- A lock around the prefetch makes the other rows wait, then use the cache.

## Related

- CIP: 0008 (bulk prefetch)
- Backlog: `backlog/features/2026-12-23_cip0034-vongole-shared-openai-client.md`

## Progress Updates

### 2026-12-27

Task created and fix implemented on `embed-rate-limit-retry`.

GitHub PR 54 merged with green CI. Task completed.
