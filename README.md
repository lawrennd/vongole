# vongole

Verified **assessment compute registry** for the [lynguine](https://github.com/lawrennd/lynguine) Data Oriented Architecture stack.

vongole is not a fat helper library. It admits stateless compute components under an explicit evidence model (spec + implementations + verification ladder), sitting between lynguine (storage / access compute) and applications such as [referia](https://github.com/lawrennd/referia).

Design source of truth: [lynguine CIP-0007](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007.md).

## Status

Alpha (`0.1.0a5`). CIP-0001–0005 **Closed** where applicable; CIP-0006 Proposed; **CIP-0007 In Progress** (registry without hard lynguine). REQ-0001–0003 Validated; REQ-0004 Ready (registry-first).

- Core: Admission API `register_component` / `Spec` / `Evidence` — **no hard lynguine dep**
- Optional `[engine]`: `vongole.Compute` subclasses lynguine (interim until lynguine CIP-0021 composition)
- Access-namespace shadow checks via `set_access_namespace` / `access_namespace`
- Stored L1 artefact `vongole/evidence/seeds.json` (reverify with `VONGOLE_REVERIFY_L1=1`)
- Family extras (`nlp`, `llm`, `distance`, `viz`, `grain`)

## Install

### Registry only (no lynguine)

```bash
uv sync
# or
pip install "vongole @ git+https://github.com/lawrennd/vongole.git"
```

### With interim engine subclass

```bash
uv sync --extra engine
# or
pip install 'vongole[engine]'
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
uv pip install -e ../lynguine
uv sync --extra engine
uv pip install -e .
```

Smoke check:

```bash
uv run python -c "from vongole import register_component, access_namespace; print(sorted(access_namespace())[:3])"
uv run python -c "from vongole import Compute; print(Compute)"  # needs [engine]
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
| `vongole/usage.py` | What each LLM request used, for a caller that asks |
| `vongole/evidence/` | Stored L1 artefact (`seeds.json`) + load/write helpers |
| `vongole/access.py` | Lets lynguine register its own functions, such as `render_liquid` (CIP-000F) |
| `vongole/claims/` | Claims about components, their manifest, and the checks behind them (CIP-000F) |
| `vongole/seeds.py` | Seed catalogue + deferred/out-of-scope inventory |
| `vongole/functions/` | Seed implementations (numeric, text, grain, …) |
| `vongole/assess/compute.py` | `Compute` with restricted / unrestricted profiles |
| `vongole/harness.py` | Restricted harness + recorded-response stub |
| `tests/` | Admission, seeds, harness, CIP-0004 gates |
| `tenets/vongole/` | Project tenets (WHY) |
| `requirements/` | Requirements (WHAT) — REQ-0001–0003 |
| `cip/` | CIP-0001–0005 (HOW) |
| `backlog/infrastructure/` | Implementation tasks |

### LLM usage

The `llm_*` functions return only text or vectors. To see the tokens each request used and
the model that answered, open a block around the call:

```python
from vongole import collect_llm_usage

with collect_llm_usage() as usage:
    reply = llm_complete("Hello")
usage[0].input_tokens
```

- There is one record for each successful request. A value that the provider does not report
  is `None`, not zero.
- Open the block on the thread that calls the function.
- An injected `complete=` or `embed=` is not measured. It can report its own usage with
  `record_llm_usage`.
- When `llm_embed_extraction_phrases` prefetches whole columns, the first row to run makes
  the requests for all of them, so their usage is recorded against that row.

### Evidence reverify

Default `load_seeds()` attaches L1 from `vongole/evidence/seeds.json` (no grain re-fit). Each record holds a digest of the function's module and the `vongole.functions` modules it imports, so evidence is refused once that code changes (comments included). To regenerate after changing code, Specs or examples:

```bash
VONGOLE_REVERIFY_L1=1 uv run python -c "from vongole.seeds import load_seeds; load_seeds()"
```

Install the `distance` extra first (`uv sync --extra distance`), because this runs the document distance function, which needs POT.

This also runs the MPPCA core property checks in `vongole/evidence/mppca_core.py`, which L2 evidence stands for. If any check fails, regeneration stops and `seeds.json` is left as it was.

### Claims

A claim says that a component has a property, such as `no-generative-ai`, `local-only` or
`deterministic`. It records who says so and whether it was declared, reviewed or tested.
Claims do not affect loading or running a component. The manifest is
`vongole/claims/manifest.json`. A component with no claim is unknown, not unsuitable.

```bash
vongole claims report
vongole claims reaffirm NAME --by "A. Person"
vongole claims check-determinism
```

- A claim goes stale, and counts as unknown, when the component's code or spec changes.
  Read the change, then renew the claim by name. Regenerating evidence does not renew it.
- A `no-generative-ai` claim must be reviewed, with a note, if the code imports a known LLM
  client. The check cannot see models called over plain HTTP, imports built at run time,
  functions passed in by the caller, or code in other packages, including lynguine.
- `check-determinism` runs each component's examples in three processes. A pass means that
  no difference was found, not that the component is proved deterministic. A pass without
  an optional package that the code imports is not recorded unless `--allow-missing` names
  it.

### Policies

A policy is a TOML file that says which claims a set of components needs, and on what
basis:

```toml
name = "no-generative-ai-assessment"
version = "1"
mode = "enforce"            # or "report"

[require.no-generative-ai]
basis = ["declared", "reviewed"]

[require.local-only]
basis = ["declared", "reviewed", "tested"]
```

```bash
vongole policy check --policy policy.toml add word_count
vongole policy check --policy policy.toml --all
```

- **No pipeline is stopped yet.** The command checks the names you give it. In `enforce`
  mode it exits with status 1 if any fail, so a script can act on that. From Python,
  `require_components` in `vongole.claims.policy_check` raises an error.
- Anything unknown fails: a missing or stale claim, a candidate, a function that belongs to
  lynguine, or a name that vongole does not have.
- Three settings are optional for each claim. `independent_review = true` needs a review by
  someone other than the author. `max_age_days = 365` limits a claim's age.
  `match_packages = true` needs the package versions recorded with the claim.

### Signatures

An SSH signature shows who stands behind a manifest, and that it has not changed since.

```bash
vongole claims sign --key ~/.ssh/id_ed25519 --manifest claims.json
vongole claims verify --allowed-signers allowed_signers --signer reviews@example.org \
    --manifest claims.json
```

The signature is kept in `claims.json.sig`. `allowed_signers` lists the people you trust and
their public keys, in the format that `ssh-keygen` uses:

```text
reviews@example.org ssh-ed25519 AAAA...
```

A policy can then say whom it trusts for each claim. Every required claim must list
`signers`:

```toml
allowed_signers = "allowed_signers"     # above the first [require...]; relative to the policy

[require.no-generative-ai]
basis = ["reviewed"]
signers = ["reviews@example.org"]
```

- A signature covers the whole manifest. It does not prove that the authors and reviewers
  named in it made their claims.
- Changing a manifest's claims removes its signature. Read them and sign again.
- Get a signer's public key from somewhere you trust, not from beside the manifest.
- vongole's own manifest is not signed yet.
- Signing and checking need `ssh-keygen`, which some small containers do not have.

## Governance

| Layer | Artifacts |
|-------|-----------|
| WHY | `verified-component-registry`, `tempered-verification`, `extend-lynguine-dont-fork` |
| WHAT | [REQ-0001](requirements/req0001_verified-component-admission.md), [REQ-0002](requirements/req0002_restricted-compute-profile.md), [REQ-0003](requirements/req0003_lynguine-dependent-compute-package.md) |
| HOW | [CIP-0001](cip/cip0001.md) (local) · lynguine [CIP-0007](https://github.com/lawrennd/lynguine/blob/main/cip/cip0007.md) (cross-repo) |

## Related

- lynguine CIP-0007 — package split and verified registry
- lynguine CIP-0011 — honest three-phase compute in the base engine (not a blocker for Phase 2b–2d)
