# vongole

Verified **assessment compute registry** for the [lynguine](https://github.com/lawrennd/lynguine) Data Oriented Architecture stack.

vongole is not a fat helper library. It admits stateless compute components under an explicit evidence model (spec + implementations + verification ladder), sitting between lynguine (storage / access compute) and applications such as [referia](https://github.com/lawrennd/referia).

Design source of truth: [lynguine CIP-0007](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007.md).

## Status

Alpha (`0.1.0a4`). CIP-0001 / CIP-0002 **Closed**; CIP-0003 **In Progress** (Waves A–E admitted; dataframe/`map` still deferred). REQ-0001–0003 **Validated** (package side):

- `vongole.Compute` subclasses `lynguine.assess.compute.Compute`
- Admission API: `register_component` / `Spec` / `Evidence` (L0/L1)
- First pure seed batch (numeric + simple text; extras-heavy deferred)
- Restricted profile + harness (no referia dependency)
- CI runs import smoke + harness smoke + full pytest

Still open: docs compression, family extras when deferred seeds land, referia inheritance (CIP-0007 Phases 3–5).

## Install

### From Git (CI / consumers)

```bash
uv sync
# or
pip install "vongole @ git+https://github.com/lawrennd/vongole.git"
```

Optional family extras are declared (`nlp`, `llm`, `distance`, `viz`) but still empty until deferred seeds land:

```bash
uv sync --extra llm
```

### Editable alongside lynguine / referia worktrees

Typical sibling layout:

```text
~/lawrennd/lynguine
~/lawrennd/vongole
~/lawrennd/referia
```

From this repo:

```bash
# Use a local lynguine instead of the Git main pin in pyproject.toml
uv pip install -e ../lynguine
uv pip install -e .

# Or, with poetry (referia convention)
poetry install   # once poetry/uv lock story is settled
```

Smoke check:

```bash
uv run python -c "from vongole import Compute, register_component; print(Compute)"
uv run pytest
```

Restricted harness without referia:

```bash
uv run python -c "from vongole.harness import run_restricted; print(run_restricted('word_count', text='a b c').output)"
```

For referia development once it inherits vongole, install editable vongole into the same environment as editable lynguine and referia.

## Layout

| Path | Role |
|------|------|
| `vongole/registry.py` | Admission API (`register_component`, Spec, Evidence) |
| `vongole/seeds.py` | First pure seed batch + deferred inventory |
| `vongole/functions/` | Seed implementations (numeric, text) |
| `vongole/assess/compute.py` | `Compute` with restricted / unrestricted profiles |
| `vongole/harness.py` | Restricted harness + recorded-response stub |
| `tests/` | Admission, seeds, harness, import smoke |
| `tenets/vongole/` | Project tenets (WHY) |
| `requirements/` | Requirements (WHAT) — REQ-0001–0003 |
| `cip/cip0001.md` | Starting CIP (HOW) — Closed (`compressed: false`) |
| `backlog/infrastructure/` | Phase 2b–2d tasks (Completed) |

## Governance

| Layer | Artifacts |
|-------|-----------|
| WHY | `verified-component-registry`, `tempered-verification`, `extend-lynguine-dont-fork` |
| WHAT | [REQ-0001](requirements/req0001_verified-component-admission.md), [REQ-0002](requirements/req0002_restricted-compute-profile.md), [REQ-0003](requirements/req0003_lynguine-dependent-compute-package.md) |
| HOW | [CIP-0001](cip/cip0001.md) (local) · lynguine [CIP-0007](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007.md) (cross-repo) |

## Related

- lynguine CIP-0007 — package split and verified registry
- lynguine CIP-0011 — honest three-phase compute in the base engine (not a blocker for Phase 2b–2d)
