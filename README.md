# vongole

Verified **assessment compute registry** for the [lynguine](https://github.com/lawrennd/lynguine) Data Oriented Architecture stack.

vongole is not a fat helper library. It admits stateless compute components under an explicit evidence model (spec + implementations + verification ladder), sitting between lynguine (storage / access compute) and applications such as [referia](https://github.com/lawrennd/referia).

Design source of truth: [lynguine CIP-0007](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007.md).

## Status

Alpha (`0.1.0a4`). CIP-0001–0004 **Closed**; CIP-0005 **In Progress** (grain MPPCA decompose, Phases 1–2). REQ-0001–0003 **Validated** (package side):

- `vongole.Compute` subclasses `lynguine.assess.compute.Compute`
- Admission API: `register_component` / `Spec` / `Evidence` (L0 Spec↔signature, L1 examples)
- Stored L1 artefact `vongole/evidence/seeds.json` (reverify with `VONGOLE_REVERIFY_L1=1`)
- Family waves A–E admitted (datetime, nlp/text, viz, llm, grain/VQ)
- Restricted profile + harness (no referia dependency)
- CI runs import smoke + harness smoke + full pytest

Still open: CIP-0005 Phase 1–2 implementation, CIP compression into formal docs, optional Wave F naming/aliases, referia inheritance (lynguine CIP-0007 Phases 3–5).

## Install

### From Git (CI / consumers)

```bash
uv sync
# or
pip install "vongole @ git+https://github.com/lawrennd/vongole.git"
```

Optional family extras (`nlp`, `llm`, `distance`, `viz`, `grain`):

```bash
uv sync --extra llm
uv sync --extra grain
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
| `vongole/registry.py` | Admission API (`register_component`, Spec, Evidence, L0/L1) |
| `vongole/evidence/` | Stored L1 artefact (`seeds.json`) + load/write helpers |
| `vongole/seeds.py` | Seed catalogue + deferred/out-of-scope inventory |
| `vongole/functions/` | Seed implementations (numeric, text, grain, …) |
| `vongole/assess/compute.py` | `Compute` with restricted / unrestricted profiles |
| `vongole/harness.py` | Restricted harness + recorded-response stub |
| `tests/` | Admission, seeds, harness, CIP-0004 gates |
| `tenets/vongole/` | Project tenets (WHY) |
| `requirements/` | Requirements (WHAT) — REQ-0001–0003 |
| `cip/` | CIP-0001–0005 (HOW) |
| `backlog/infrastructure/` | Implementation tasks |

### Evidence reverify

Default `load_seeds()` attaches L1 from `vongole/evidence/seeds.json` (no grain re-fit). To regenerate after changing Specs/examples:

```bash
VONGOLE_REVERIFY_L1=1 uv run python -c "from vongole.seeds import load_seeds; load_seeds()"
```

## Governance

| Layer | Artifacts |
|-------|-----------|
| WHY | `verified-component-registry`, `tempered-verification`, `extend-lynguine-dont-fork` |
| WHAT | [REQ-0001](requirements/req0001_verified-component-admission.md), [REQ-0002](requirements/req0002_restricted-compute-profile.md), [REQ-0003](requirements/req0003_lynguine-dependent-compute-package.md) |
| HOW | [CIP-0001](cip/cip0001.md) (local) · lynguine [CIP-0007](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007.md) (cross-repo) |

## Related

- lynguine CIP-0007 — package split and verified registry
- lynguine CIP-0011 — honest three-phase compute in the base engine (not a blocker for Phase 2b–2d)
