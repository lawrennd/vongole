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

from vongole.functions.grain.mppca import (
    MPPCAFit,
    fit_from_responsibilities,
    fit_weighted_ppca,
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


def _l2_rows(X: np.ndarray) -> np.ndarray:
    X = np.asarray(X, dtype=float)
    return X / np.linalg.norm(X, axis=1, keepdims=True)


def _random_embeddings(n: int, d: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return _l2_rows(rng.normal(size=(n, d)))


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


@pytest.mark.parametrize("seed", [0, 1, 11])
@pytest.mark.parametrize("k", [1, 2, 3])
def test_l2_row_stochastic_and_pi_mean(seed, k):
    X = _random_embeddings(36, 10, seed)
    fit = mppca_fit(X, k=k, sigma2=0.015, seed=seed, max_iter=30)
    R = fit.responsibilities
    assert R.shape == (X.shape[0], k)
    assert np.allclose(R.sum(axis=1), 1.0, atol=1e-10)
    assert np.allclose(fit.pi.sum(), 1.0, atol=1e-10)
    assert np.allclose(fit.pi, R.mean(axis=0), atol=1e-10)


def test_l2_em_ll_nondecreasing():
    X = _random_embeddings(40, 8, seed=5)
    fit = mppca_fit(
        X, k=3, sigma2=0.02, seed=5, max_iter=40, collect_ll_history=True
    )
    hist = fit.ll_history
    assert len(hist) >= 1
    diffs = np.diff(np.asarray(hist, dtype=float))
    assert np.all(diffs >= -1e-9), f"LL decreased: {hist}"


def test_l2_seed_determinism_bitwise():
    X = _random_embeddings(32, 9, seed=9)
    a = mppca_fit(X, k=3, sigma2=0.02, seed=19, max_iter=25).to_dict()
    b = mppca_fit(X, k=3, sigma2=0.02, seed=19, max_iter=25).to_dict()
    assert np.array_equal(a["responsibilities"], b["responsibilities"])
    assert np.array_equal(a["means"], b["means"])
    assert np.array_equal(a["pi"], b["pi"])
    for ca, cb in zip(a["component_fits"], b["component_fits"]):
        assert np.array_equal(ca["mu"], cb["mu"])
        assert np.array_equal(ca["U_q"], cb["U_q"])
        assert np.array_equal(ca["lambdas_q"], cb["lambdas_q"])


def test_l2_k1_matches_weighted_ppca_subspace():
    X = _random_embeddings(50, 12, seed=3)
    fit = mppca_fit(X, k=1, sigma2=0.01, seed=3, max_iter=5)
    cf = fit.components[0]
    weights = np.ones(X.shape[0], dtype=float)
    lead = fit_weighted_ppca(X, weights, sigma2=0.01, seed=3)
    U_fit = np.asarray(cf.U_q).copy()
    U_lead = np.asarray(lead["U_q"]).copy()
    assert U_fit.shape == U_lead.shape
    q = U_fit.shape[1]
    for j in range(q):
        if float(U_fit[:, j] @ U_lead[:, j]) < 0:
            U_lead[:, j] *= -1
    assert np.allclose(U_fit, U_lead, atol=1e-8)
    assert np.allclose(cf.mu, lead["mu"], atol=1e-8)


def test_l2_propose_split_mass_conservation():
    X = _random_embeddings(45, 10, seed=8)
    fit = mppca_fit(X, k=2, sigma2=0.02, seed=8, max_iter=20)
    parent = 1
    R_before = fit.responsibilities.copy()
    out = propose_split(X, fit, topic_id=parent, seed=2, max_iter=12, n_restarts=4)
    child_R = out["child_responsibilities"]
    n_children = child_R.shape[1]
    assert np.allclose(child_R.sum(axis=1), R_before[:, parent], atol=1e-9)
    R_after = np.asarray(out["fit"]["responsibilities"])
    assert np.allclose(R_after[:, :parent], R_before[:, :parent], atol=1e-9)
    right_before = R_before[:, parent + 1 :]
    right_after = R_after[:, parent + n_children :]
    assert np.allclose(right_after, right_before, atol=1e-9)
    assert np.allclose(R_after.sum(axis=1), 1.0, atol=1e-9)


def test_l2_fit_from_responsibilities_max_iter0_fixed_point():
    X = _random_embeddings(30, 8, seed=4)
    base = mppca_fit(X, k=2, sigma2=0.02, seed=4, max_iter=15)
    R = base.responsibilities
    a = fit_from_responsibilities(X, R, sigma2=0.02, seed=4, max_iter=0)
    b = fit_from_responsibilities(
        X, a.responsibilities, sigma2=0.02, seed=4, max_iter=0
    )
    assert np.array_equal(a.responsibilities, R)
    assert np.array_equal(a.responsibilities, b.responsibilities)
    assert np.allclose(a.means, b.means, atol=1e-12)
    assert np.allclose(a.pi, b.pi, atol=1e-12)
    for ca, cb in zip(a.components, b.components):
        assert np.allclose(ca.mu, cb.mu, atol=1e-12)
        assert np.allclose(ca.U_q, cb.U_q, atol=1e-12)
