---
id: "2026-12-23_provider-agnostic-llm-helpers"
title: "Make the llm_* helpers provider-agnostic (OpenAI, Anthropic, others)"
status: "Proposed"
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
- providers
---

# Task: Make the `llm_*` helpers provider-agnostic

## Description

`vongole.functions.llm` calls `openai.OpenAI()` directly, both in the default
completion path and in `llm_embed`, and the shared client added for referia
CIP-002B is keyed on the `OPENAI_*` environment variables. The pooling rule
(lynguine CIP-0034) and referia's concurrent populate-all do not depend on the
provider: they only look at the declared `effect`. The limitation is confined
to vongole.

Introduce a small provider layer so `llm_chat`, `llm_complete`, `llm_extract`
and the other helpers can use Anthropic or another provider. The cached-client
pattern becomes one cached client per provider, keyed on that provider's
environment. Referia's `LLMManager` already supports OpenAI and Anthropic and
can inform the shape.

## Open Questions

- How is the provider selected: a function argument, an environment variable,
  or a configuration entry? The choice affects the function specs, so write a
  CIP first if the spec shape changes.
- Anthropic has no embedding endpoint. `llm_embed` needs a separate backend
  choice, or stays OpenAI-only with a clear error.
- Optional dependencies: a `vongole[llm]` extra per provider, or one extra with
  both?
- The `complete=` / `embed=` injection points already give a provider-neutral
  seam. Document them as the supported route until this lands.

## Acceptance Criteria

- [ ] A helper can run against Anthropic with no change to its callers beyond selecting the provider.
- [ ] Each provider has one thread-safe cached client, with tests like `tests/test_llm_shared_client.py`.
- [ ] Missing-dependency and missing-key errors name the provider.
- [ ] Declared `effect` stays `external` for all providers.
- [ ] Existing OpenAI behaviour and tests are unchanged.

## Related

- Referia CIP-002B (concurrent populate-all) and lynguine CIP-0034: independent of this task; neither requires it.
- `2026-12-23_cip0034-vongole-shared-openai-client`

## Progress Updates

### 2026-12-23

Task created with Proposed status after noting that only vongole's helpers are
OpenAI-specific.
