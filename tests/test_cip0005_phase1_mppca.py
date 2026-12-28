"""CIP-0005 Phase 1: golden equivalence + L2 core properties.

Drift policy
------------
Goldens in ``tests/goldens/mppca_phase1.npz`` were captured from pre-split
``origin/main`` (monolithic ``grain/mppca.py``) on fixed ``X`` / seeds, on
macOS/arm64. They freeze the *model* against the split refactor.

Cross-platform notes (documented float tol — CIP Phase 1 acceptance):

- ``sklearn.KMeans`` component **label order** is not portable across
  OS/BLAS. Golden fit / split comparisons align columns before checking.
- SVD / EM floats may differ at ~1e-12 across platforms; use ``allclose``.
- Same-process seed determinism stays **bit-for-bit** (L2 property).

If aligned residuals exceed the documented tol after a code change, **stop**
— do not fix forward; diagnose the split or revert. Do not regenerate
goldens to paper over a behaviour change.
"""

from __future__ import annotations

from itertools import permutations
from pathlib import Path

import numpy as np
import pytest

from vongole.evidence.mppca_core import CHECKS
from vongole.functions.grain.mppca import (
    MPPCAFit,
    fit_from_responsibilities,
    mppca_fit,
    propose_split,
)

GOLDEN = Path(__file__).parent / "goldens" / "mppca_phase1.npz"

# Platform float noise for PPCA / EM (not bitwise across OS/BLAS).
_GOLDEN_ATOL = 1e-8
_GOLDEN_RTOL = 1e-7


@pytest.fixture(scope="module")
def golden():
    if not GOLDEN.is_file():
        pytest.fail(f"missing golden fixture {GOLDEN}")
    return np.load(GOLDEN)


def _best_column_perm(got: np.ndarray, ref: np.ndarray) -> list[int]:
    """Permute ``got`` columns to minimise max |got−ref| vs ``ref``."""
    got = np.asarray(got, dtype=float)
    ref = np.asarray(ref, dtype=float)
    k = ref.shape[1]
    assert got.shape == ref.shape
    best_md = None
    best_p: list[int] = list(range(k))
    for p in permutations(range(k)):
        md = float(np.max(np.abs(got[:, list(p)] - ref)))
        if best_md is None or md < best_md:
            best_md = md
            best_p = list(p)
    return best_p


def _permute_fit_dict(d: dict, perm: list[int]) -> dict:
    """Apply a component permutation to a legacy fit dict."""
    out = dict(d)
    out["responsibilities"] = np.asarray(d["responsibilities"])[:, perm]
    out["means"] = np.asarray(d["means"])[perm]
    out["pi"] = np.asarray(d["pi"])[perm]
    cfs = list(d.get("component_fits") or [])
    if cfs:
        out["component_fits"] = [cfs[i] for i in perm]
    return out


def _assert_allclose(a, b, *, what: str) -> None:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if not np.allclose(a, b, rtol=_GOLDEN_RTOL, atol=_GOLDEN_ATOL):
        md = float(np.max(np.abs(a - b))) if a.shape == b.shape else float("nan")
        pytest.fail(f"{what}: max|Δ|={md} (rtol={_GOLDEN_RTOL}, atol={_GOLDEN_ATOL})")


# ---------------------------------------------------------------------------
# Golden equivalence (behaviour-preserving split; platform-tolerant)
# ---------------------------------------------------------------------------


def test_golden_mppca_fit_aligned(golden):
    X = golden["X"]
    fit = mppca_fit(X, k=3, sigma2=0.02, seed=7, max_iter=25)
    assert isinstance(fit, MPPCAFit)
    d = fit.to_dict()
    perm = _best_column_perm(d["responsibilities"], golden["fit_R"])
    d = _permute_fit_dict(d, perm)
    _assert_allclose(d["responsibilities"], golden["fit_R"], what="fit R")
    _assert_allclose(d["means"], golden["fit_means"], what="fit means")
    _assert_allclose(d["pi"], golden["fit_pi"], what="fit pi")
    assert d["n_iter"] == int(golden["fit_n_iter"][0])
    assert bool(d["collapsed"]) == bool(golden["fit_collapsed"][0])
    _assert_allclose(
        np.stack([c["mu"] for c in d["component_fits"]]),
        golden["fit_cf_mu"],
        what="fit component mu",
    )


def test_golden_fit_from_responsibilities_close(golden):
    """No label ambiguity — start from fixed R_soft; allow float tol."""
    X = golden["X"]
    fit2 = fit_from_responsibilities(
        X, golden["R_soft"], sigma2=0.02, seed=7, max_iter=10
    ).to_dict()
    _assert_allclose(fit2["responsibilities"], golden["fit2_R"], what="fit2 R")
    _assert_allclose(fit2["means"], golden["fit2_means"], what="fit2 means")
    _assert_allclose(fit2["pi"], golden["fit2_pi"], what="fit2 pi")
    _assert_allclose(
        np.stack([c["mu"] for c in fit2["component_fits"]]),
        golden["fit2_cf_mu"],
        what="fit2 component mu",
    )


def test_golden_propose_split_aligned(golden):
    X = golden["X"]
    fit = mppca_fit(X, k=3, sigma2=0.02, seed=7, max_iter=25)
    # Align seed fit to golden label order before split so parent topic_id=0
    # refers to the same mass column the golden capture used.
    d = fit.to_dict()
    perm = _best_column_perm(d["responsibilities"], golden["fit_R"])
    d = _permute_fit_dict(d, perm)
    out = propose_split(X, d, topic_id=0, seed=3, max_iter=15, n_restarts=4)
    # After split, k=4; align all columns (child order is mass-sorted in both).
    R = np.asarray(out["fit"]["responsibilities"])
    perm4 = _best_column_perm(R, golden["split_R"])
    R = R[:, perm4]
    means = np.asarray(out["fit"]["means"])[perm4]
    pi = np.asarray(out["fit"]["pi"])[perm4]
    _assert_allclose(R, golden["split_R"], what="split R")
    _assert_allclose(means, golden["split_means"], what="split means")
    _assert_allclose(pi, golden["split_pi"], what="split pi")
    # Child soft columns: align within the 2-wide child block vs golden.
    child = np.asarray(out["child_responsibilities"])
    child_perm = _best_column_perm(child, golden["split_child_R"])
    _assert_allclose(
        child[:, child_perm], golden["split_child_R"], what="split child R"
    )
    assert len(out["dirty"]) == 2


# ---------------------------------------------------------------------------
# L2 core properties (CIP-0005 Layer 1 list)
# ---------------------------------------------------------------------------


# Defined in the package, because regenerating evidence runs the same checks.
@pytest.mark.parametrize("name", CHECKS)
def test_l2_core_property(name):
    CHECKS[name]()
