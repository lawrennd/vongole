# vongole

Verified **assessment compute registry** for the [lynguine](https://github.com/lawrennd/lynguine) Data Oriented Architecture stack.

vongole is not a fat helper library. It admits stateless compute components under an explicit evidence model (spec + implementations + verification ladder), sitting between lynguine (storage / access compute) and applications such as [referia](https://github.com/lawrennd/referia).

Design source of truth: [lynguine CIP-0007](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007.md).

## Status

Alpha skeleton (`0.1.0a1`).

- `vongole.Compute` subclasses `lynguine.assess.compute.Compute`
- Admission API, seed migration from referia, and restricted harness are **not** in this commit (CIP-0007 Phase 2b–2d)

## Install

### From Git (CI / consumers)

```bash
uv sync
# or
pip install "vongole @ git+https://github.com/lawrennd/vongole.git"
```

Optional family extras are declared (`nlp`, `llm`, `distance`, `viz`) but empty until seeds land:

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
uv run python -c "from vongole import Compute; print(Compute)"
uv run pytest
```

For referia development once it inherits vongole, install editable vongole into the same environment as editable lynguine and referia.

## Layout

| Path | Role |
|------|------|
| `vongole/assess/compute.py` | `Compute` subclass (registry later) |
| `tests/` | Import / smoke tests |
| `tenets/vongole/` | Project tenets (WHY) |
| `requirements/` | Requirements (WHAT) — REQ-0001–0003 |
| `cip/cip0001.md` | Starting CIP (HOW) — Proposed; points at lynguine CIP-0007 |
| `backlog/` | Tasks (DO) — created after CIP-0001 Accept |

## Governance

| Layer | Artifacts |
|-------|-----------|
| WHY | `verified-component-registry`, `tempered-verification`, `extend-lynguine-dont-fork` |
| WHAT | [REQ-0001](requirements/req0001_verified-component-admission.md), [REQ-0002](requirements/req0002_restricted-compute-profile.md), [REQ-0003](requirements/req0003_lynguine-dependent-compute-package.md) |
| HOW | [CIP-0001](cip/cip0001.md) (local) · lynguine [CIP-0007](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007.md) (cross-repo) |

## Related

- lynguine CIP-0007 — package split and verified registry
- lynguine CIP-0011 — honest three-phase compute in the base engine (prerequisite for phase claims)
