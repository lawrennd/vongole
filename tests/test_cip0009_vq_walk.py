"""CIP-0009: VQ projection-walk builder golden test, admission, and fit/figure split.

Golden fixture ``tests/goldens/vq_projection_walk.json`` was recorded from
``referia.util.plotly_figures.vq_projection_walk_plotly_spec`` at referia
commit ``e0ef1274188771ceaaced3eeebd9da110406d167`` on a seeded 40×10 matrix
with 4 cells and 8 walk frames.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from vongole.functions.grain import figures as figures_mod
from vongole.functions.grain.figures import (
    _cluster_cov2,
    _ellipse_polyline,
    _qr_stiefel,
    stiefel_step_scale,
    vq_projection_walk_plotly_spec,
)

GOLDEN_PATH = Path(__file__).parent / "goldens" / "vq_projection_walk.json"
EXPECTED_REFERIA_COMMIT = "e0ef1274188771ceaaced3eeebd9da110406d167"


def _strip_xy(trace_or_frame_item: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in trace_or_frame_item.items() if k not in {"x", "y"}}


def _split_none_segments(
    xs: list[float | None], ys: list[float | None]
) -> list[np.ndarray]:
    assert len(xs) == len(ys)
    segs: list[np.ndarray] = []
    cur: list[tuple[float, float]] = []
    for x, y in zip(xs, ys):
        if x is None or y is None:
            assert x is None and y is None
            if cur:
                segs.append(np.asarray(cur, dtype=float))
                cur = []
        else:
            cur.append((float(x), float(y)))
    if cur:
        segs.append(np.asarray(cur, dtype=float))
    return segs


def _assert_xy_match_up_to_axis_sign(
    got_x: list[float],
    got_y: list[float],
    exp_x: list[float],
    exp_y: list[float],
    *,
    atol: float = 1e-8,
    rtol: float = 1e-7,
) -> tuple[float, float]:
    """Assert 2-D coordinates match ``(sx * exp_x, sy * exp_y)`` for signs in {-1, +1}."""
    gx = np.asarray(got_x, dtype=float)
    gy = np.asarray(got_y, dtype=float)
    ex = np.asarray(exp_x, dtype=float)
    ey = np.asarray(exp_y, dtype=float)
    assert gx.shape == ex.shape and gy.shape == ey.shape
    for sx in (1.0, -1.0):
        if np.allclose(gx, sx * ex, atol=atol, rtol=rtol):
            for sy in (1.0, -1.0):
                if np.allclose(gy, sy * ey, atol=atol, rtol=rtol):
                    return sx, sy
    pytest.fail(
        f"2-D coordinates differ beyond sign flip: "
        f"max |dx|={min(np.max(np.abs(gx - ex)), np.max(np.abs(gx + ex)))}, "
        f"max |dy|={min(np.max(np.abs(gy - ey)), np.max(np.abs(gy + ey)))}"
    )


def test_figures_module_imports_only_stdlib_and_numpy(monkeypatch):
    src = Path(figures_mod.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported_roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imported_roots.add(node.module.split(".")[0])

    # ``vongole`` covers the CIP-000A candidate delegation in the remaining stubs.
    assert imported_roots <= {"__future__", "typing", "numpy", "vongole"}
    assert "sklearn" not in imported_roots
    assert "plotly" not in imported_roots
    assert "referia" not in imported_roots

    # Also verify runtime execution with sklearn and plotly blocked.
    monkeypatch.setitem(__import__("sys").modules, "sklearn", None)
    monkeypatch.setitem(__import__("sys").modules, "plotly", None)
    rng = np.random.default_rng(0)
    X = rng.normal(size=(12, 4))
    y = np.repeat(np.arange(3), 4)
    C = np.vstack([X[y == j].mean(axis=0) for j in range(3)])
    spec = vq_projection_walk_plotly_spec(X, y, C, n_frames=4, subspace=3, seed=0)
    assert spec is not None and len(spec["frames"]) == 4


def test_vq_projection_walk_matches_referia_golden():
    assert GOLDEN_PATH.is_file(), f"missing golden fixture {GOLDEN_PATH}"
    payload = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    assert payload["referia_commit"] == EXPECTED_REFERIA_COMMIT

    inp = payload["inputs"]
    expected = payload["spec"]

    got = vq_projection_walk_plotly_spec(
        np.asarray(inp["embeddings"], dtype=float),
        np.asarray(inp["labels"], dtype=int),
        np.asarray(inp["centres"], dtype=float),
        phrases=inp["phrases"],
        masses=np.asarray(inp["masses"], dtype=float),
        n_frames=inp["n_frames"],
        speed=inp["speed"],
        subspace=inp["subspace"],
        linger=inp["linger"],
        seed=inp["seed"],
    )
    assert got is not None

    # Exact structural equality on layout, top-level keys, non-coordinate trace metadata.
    assert set(got.keys()) == {"data", "layout", "frames"}
    assert got["layout"] == expected["layout"]
    assert len(got["data"]) == len(expected["data"]) == 3
    for g_tr, e_tr in zip(got["data"], expected["data"]):
        assert _strip_xy(g_tr) == _strip_xy(e_tr)

    # First-frame coordinates in data[0] (phrases) and data[1] (centres) share the
    # same axis signs; ellipses in data[2] enclose the same 1-SD contour.
    sx0, sy0 = _assert_xy_match_up_to_axis_sign(
        got["data"][0]["x"],
        got["data"][0]["y"],
        expected["data"][0]["x"],
        expected["data"][0]["y"],
    )
    np.testing.assert_allclose(
        got["data"][1]["x"], sx0 * np.asarray(expected["data"][1]["x"]), atol=1e-8
    )
    np.testing.assert_allclose(
        got["data"][1]["y"], sy0 * np.asarray(expected["data"][1]["y"]), atol=1e-8
    )

    assert len(got["frames"]) == len(expected["frames"]) == inp["n_frames"]
    for g_fr, e_fr in zip(got["frames"], expected["frames"]):
        assert g_fr["name"] == e_fr["name"]
        assert len(g_fr["data"]) == len(e_fr["data"]) == 3
        sx, sy = _assert_xy_match_up_to_axis_sign(
            g_fr["data"][0]["x"],
            g_fr["data"][0]["y"],
            e_fr["data"][0]["x"],
            e_fr["data"][0]["y"],
        )
        np.testing.assert_allclose(
            g_fr["data"][1]["x"],
            sx * np.asarray(e_fr["data"][1]["x"]),
            atol=1e-8,
        )
        np.testing.assert_allclose(
            g_fr["data"][1]["y"],
            sy * np.asarray(e_fr["data"][1]["y"]),
            atol=1e-8,
        )
        g_segs = _split_none_segments(g_fr["data"][2]["x"], g_fr["data"][2]["y"])
        e_segs = _split_none_segments(e_fr["data"][2]["x"], e_fr["data"][2]["y"])
        assert len(g_segs) == len(e_segs) == 4
        for g_seg, e_seg in zip(g_segs, e_segs):
            # Compare ellipse centre and covariance (invariant to parameterisation phase).
            np.testing.assert_allclose(
                g_seg[:-1].mean(axis=0),
                np.array([sx, sy]) * e_seg[:-1].mean(axis=0),
                atol=1e-8,
            )
            np.testing.assert_allclose(
                np.cov(g_seg[:-1], rowvar=False),
                np.diag([sx, sy])
                @ np.cov(e_seg[:-1], rowvar=False)
                @ np.diag([sx, sy]),
                atol=1e-8,
            )


def test_walk_builder_helpers_and_edge_cases():
    fast = stiefel_step_scale(0.1, 0.25, True)
    slow = stiefel_step_scale(0.1, 4.0, True)
    assert slow < fast
    assert stiefel_step_scale(0.1, 4.0, False) == stiefel_step_scale(0.1, 0.25, False)

    rng = np.random.default_rng(5)
    X = rng.normal(size=(12, 5))
    labels = np.zeros(12, dtype=int)
    centres = X[:2]
    assert vq_projection_walk_plotly_spec(X[:2], labels[:2], centres) is None
    assert vq_projection_walk_plotly_spec(X, labels[:3], centres) is None
    assert vq_projection_walk_plotly_spec(X, labels, np.zeros((2, 3))) is None

    long_phrase = "word " * 40
    spec = vq_projection_walk_plotly_spec(
        rng.normal(size=(20, 4)),
        np.concatenate([np.zeros(18, dtype=int), np.ones(2, dtype=int)]),
        rng.normal(size=(3, 4)),
        phrases=[long_phrase] * 20,
        masses=np.array([1.0]),
        n_frames=4,
        subspace=3,
        linger=False,
        max_points=8,
        seed=5,
    )
    assert spec is not None
    assert "linger=off" in spec["layout"]["title"]["text"]
    assert "…" in spec["data"][0]["text"][0]
    assert len(spec["data"][0]["x"]) == 8

    np.testing.assert_allclose(_cluster_cov2(np.zeros((1, 2)), 0.1), 0.01 * np.eye(2))
    nan_xy = np.array([[0.0, 0.0], [np.nan, 1.0]])
    np.testing.assert_allclose(_cluster_cov2(nan_xy, 0.2), 0.04 * np.eye(2))
    assert _ellipse_polyline([0.0], np.eye(2)) is None
    assert _ellipse_polyline([0.0, 0.0], np.zeros((2, 2))) is None
    signed = _qr_stiefel(np.array([[-1.0, 0.0], [0.0, -1.0], [0.0, 0.0]]))
    assert signed[0, 0] >= 0.0 and signed[0, 1] >= 0.0


def test_vq_walk_figure_admitted_deterministic_and_empty_safe(monkeypatch):
    import vongole.seeds as seeds_mod
    from vongole.harness import run_restricted
    from vongole.registry import admitted_compute_entries, clear_registry, get_registry
    from vongole.seeds import load_seeds

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    clear_registry()
    seeds_mod._SEEDS_LOADED = False
    try:
        load_seeds()
        reg = get_registry()
        assert "vq_walk_figure" in reg
        entry = reg["vq_walk_figure"]
        assert entry.spec.effect == "pure"
        assert entry.spec.outputs == {"vq_spec": "str"}
        assert entry.highest_evidence_level() == "L1"

        rng = np.random.default_rng(11)
        # Unnormalised embeddings with non-unit radial scale so member means
        # visibly differ from L2-normalised codebook_embeddings.
        emb = (rng.normal(size=(18, 5)) * 5.0 + np.array([10.0, -4.0, 2.0, 0.0, 1.0])).tolist()
        ids = [0] * 8 + [1] * 6 + [2] * 4
        phrases = [f"phrase {i}" for i in range(18)]

        res1 = run_restricted(
            "vq_walk_figure",
            embeddings=emb,
            cluster_ids=ids,
            phrases=phrases,
            vq_mass=[8.0, 6.0, 4.0],
            seed=3,
            vq_walk_frames=7,
            vq_walk_subspace=4,
            vq_walk_linger=True,
        ).output
        res2 = run_restricted(
            "vq_walk_figure",
            embeddings=emb,
            cluster_ids=ids,
            phrases=phrases,
            vq_mass=[8.0, 6.0, 4.0],
            seed=3,
            vq_walk_frames=7,
            vq_walk_subspace=4,
            vq_walk_linger=True,
        ).output
        assert res1 == res2
        # Also verify numpy ndarray inputs directly (as produced by Parquet / CIP-001F).
        arr_out = run_restricted(
            "vq_walk_figure",
            embeddings=np.asarray(emb, dtype=float),
            cluster_ids=np.asarray(ids, dtype=int),
            phrases=np.asarray(phrases, dtype=object),
            vq_mass=np.asarray([8.0, 6.0, 4.0], dtype=float),
            seed=3,
            vq_walk_frames=7,
            vq_walk_subspace=4,
            vq_walk_linger=True,
        ).output
        assert arr_out == res1
        assert run_restricted(
            "vq_walk_figure",
            embeddings=np.zeros((0, 5)),
            cluster_ids=np.zeros(0, dtype=int),
        ).output == {"vq_spec": ""}
        parsed = json.loads(res1["vq_spec"])
        assert len(parsed["frames"]) == 7
        assert len(parsed["data"][1]["x"]) == 3
        # Frame-0 projected centres must equal the mean of projected member phrases
        # in each cluster (which would fail if L2-normalised codebook_embeddings were used).
        px = np.asarray(parsed["data"][0]["x"], dtype=float)
        py = np.asarray(parsed["data"][0]["y"], dtype=float)
        cx = np.asarray(parsed["data"][1]["x"], dtype=float)
        cy = np.asarray(parsed["data"][1]["y"], dtype=float)
        ids_arr = np.asarray(ids, dtype=int)
        for j in range(3):
            np.testing.assert_allclose(cx[j], px[ids_arr == j].mean(), atol=1e-10)
            np.testing.assert_allclose(cy[j], py[ids_arr == j].mean(), atol=1e-10)

        # Empty / missing / mismatched inputs return {"vq_spec": ""} without raising.
        for bad_emb, bad_ids in (
            ([], []),
            (None, None),
            ("", ""),
            (float("nan"), float("nan")),
            (emb, []),
            (emb, None),
            (emb, [float("nan")] * 18),
            (emb, [0, 1]),  # mismatched length
        ):
            out_empty = run_restricted(
                "vq_walk_figure",
                embeddings=bad_emb,
                cluster_ids=bad_ids,
            ).output
            assert out_empty == {"vq_spec": ""}

        # CIP-000B NaN scalar knobs fall back to defaults (e.g. vq_walk_linger -> True).
        emitted = {
            e["name"]: e["function"]
            for e in admitted_compute_entries(minimum_level="L1")
        }
        nan = float("nan")
        nan_out = emitted["vq_walk_figure"](
            embeddings=emb,
            cluster_ids=ids,
            phrases=phrases,
            seed=nan,
            vq_walk_speed=nan,
            vq_walk_frames=nan,
            vq_walk_subspace=nan,
            vq_walk_linger=nan,
        )
        def_out = emitted["vq_walk_figure"](
            embeddings=emb,
            cluster_ids=ids,
            phrases=phrases,
        )
        assert nan_out == def_out
        parsed_nan = json.loads(nan_out["vq_spec"])
        assert len(parsed_nan["frames"]) == 48
        assert "linger=on" in parsed_nan["layout"]["title"]["text"]
    finally:
        clear_registry()
        seeds_mod._SEEDS_LOADED = False


def test_subject_vq_fit_geometry_only_and_legacy_parquet_compat(
    tmp_path, monkeypatch
):
    import vongole.seeds as seeds_mod
    from vongole.functions.grain.vq import VQ_FIT_FIELDS, VQ_WALK_FIELDS
    from vongole.harness import run_restricted
    from vongole.registry import clear_registry, get_registry
    from vongole.seeds import load_seeds

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    clear_registry()
    seeds_mod._SEEDS_LOADED = False
    try:
        load_seeds()
        reg = get_registry()
        assert VQ_FIT_FIELDS == (
            "cluster_ids",
            "codebook_embeddings",
            "codebook_phrases",
            "vq_mass",
            "n_vq",
            "vq_inertia",
            "vq_n_phrases",
        )
        assert VQ_WALK_FIELDS == ("vq_spec",)
        assert "vq_spec" not in VQ_FIT_FIELDS
        assert set(reg["subject_vq_fit"].spec.outputs) == set(VQ_FIT_FIELDS)
        assert reg["subject_vq_fit"].spec.version == "3"

        rng = np.random.default_rng(19)
        emb = rng.normal(size=(16, 4)).tolist()
        phrases = [f"p{i}" for i in range(16)]

        # Legacy walk knobs and stored-field kwargs are accepted via **_kwargs
        # without error, and vq_spec is absent from the returned mapping.
        fit_out = run_restricted(
            "subject_vq_fit",
            embeddings=emb,
            phrases=phrases,
            n_vq=4,
            force_refit=False,
            seed=0,
            kmeans_n_init=2,
            vq_walk_frames=10,
            vq_walk_speed=0.05,
            vq_walk_subspace=3,
            vq_walk_linger=False,
            vq_spec='{"frames": [1]}',
            cluster_ids=[0] * 16,
        ).output
        assert set(fit_out.keys()) == set(VQ_FIT_FIELDS)
        assert "vq_spec" not in fit_out
        assert fit_out["n_vq"] == 4
        assert fit_out["vq_n_phrases"] == 16

        # Pair with vq_walk_figure to produce the walk JSON.
        fig_out = run_restricted(
            "vq_walk_figure",
            embeddings=emb,
            cluster_ids=fit_out["cluster_ids"],
            phrases=phrases,
            vq_mass=fit_out["vq_mass"],
            seed=0,
            vq_walk_frames=6,
            vq_walk_subspace=3,
        ).output
        assert set(fig_out.keys()) == {"vq_spec"}
        parsed = json.loads(fig_out["vq_spec"])
        assert len(parsed["frames"]) == 6

        # End-to-end empty-store + legacy codebook.parquet compatibility via Compute.
        pytest.importorskip("lynguine.assess.compute")
        pd = pytest.importorskip("pandas")
        from lynguine.assess.data import CustomDataFrame

        from vongole import Compute

        # 1. Existing codebook frame (e.g. loaded from codebook.parquet) with a stored
        #    vq_spec column still loads into CustomDataFrame and survives refit without
        #    corrupting or colliding with the 7-field subject_vq_fit output.
        legacy_df = pd.DataFrame(
            [
                {
                    "embeddings": emb,
                    "phrases": phrases,
                    "n_vq": 4,
                    "seed": 0,
                    "kmeans_n_init": 2,
                    "kmeans_max_iter": 50,
                    **fit_out,
                    "vq_spec": fig_out["vq_spec"],
                }
            ],
            index=["corpus-0"],
        )
        if __import__("importlib").util.find_spec("pyarrow") is not None:
            legacy_parquet = tmp_path / "codebook.parquet"
            legacy_df.to_parquet(legacy_parquet)
            legacy_df = pd.read_parquet(legacy_parquet)
        legacy_frame = CustomDataFrame(data=legacy_df, colspecs="cache")
        assert legacy_frame.get_value_column("vq_spec") == fig_out["vq_spec"]
        assert int(legacy_frame.get_value_column("n_vq")) == 4

        # 2. Empty-store NaN knob fallback through emitted entries (works on
        #    released lynguine 0.1.2 as well as lynguine main):
        #    NaN n_vq -> default 64 (clamped to n=16); NaN vq_walk_linger -> True.
        from vongole.registry import admitted_compute_entries

        emitted = {
            e["name"]: e["function"]
            for e in admitted_compute_entries(minimum_level="L1")
        }
        empty_walk = emitted["vq_walk_figure"](
            embeddings=emb,
            cluster_ids=None,
            phrases=phrases,
            vq_mass=None,
            seed=np.nan,
            vq_walk_speed=np.nan,
            vq_walk_frames=5,
            vq_walk_subspace=3,
            vq_walk_linger=np.nan,
        )
        assert empty_walk == {"vq_spec": ""}

        empty_fit = emitted["subject_vq_fit"](
            embeddings=emb,
            phrases=phrases,
            n_vq=np.nan,
            seed=0,
            kmeans_n_init=2,
            kmeans_max_iter=np.nan,
            force_refit=True,
        )
        assert empty_fit["n_vq"] == 16  # min(default 64, n=16)
        assert "vq_spec" not in empty_fit

        fitted_walk = emitted["vq_walk_figure"](
            embeddings=emb,
            cluster_ids=empty_fit["cluster_ids"],
            phrases=phrases,
            vq_mass=empty_fit["vq_mass"],
            seed=0,
            vq_walk_speed=np.nan,
            vq_walk_frames=5,
            vq_walk_subspace=3,
            vq_walk_linger=np.nan,
        )
        spec_after = json.loads(fitted_walk["vq_spec"])
        assert len(spec_after["frames"]) == 5
        assert "linger=on" in spec_after["layout"]["title"]["text"]
    finally:
        clear_registry()
        seeds_mod._SEEDS_LOADED = False


def test_empty_store_compute_run_with_cip001f_mapping_unpack(monkeypatch):
    lynguine_compute = pytest.importorskip("lynguine.assess.compute")
    if not hasattr(lynguine_compute, "_unpack_multi_output"):
        pytest.skip("installed lynguine predates CIP-001F Mapping multi-output unpack")
    pd = pytest.importorskip("pandas")
    import vongole.seeds as seeds_mod
    from lynguine.assess.data import CustomDataFrame

    from vongole import Compute
    from vongole.functions.grain.vq import VQ_FIT_FIELDS
    from vongole.registry import clear_registry

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    clear_registry()
    seeds_mod._SEEDS_LOADED = False
    try:
        rng = np.random.default_rng(19)
        emb = rng.normal(size=(16, 4)).tolist()
        phrases = [f"p{i}" for i in range(16)]

        empty_frame = CustomDataFrame(
            data=pd.DataFrame(
                {
                    "embeddings": [emb],
                    "phrases": [phrases],
                    "n_vq": [np.nan],
                    "seed": [0],
                    "kmeans_n_init": [2],
                    "kmeans_max_iter": [np.nan],
                    "vq_walk_frames": [5],
                    "vq_walk_speed": [np.nan],
                    "vq_walk_subspace": [3],
                    "vq_walk_linger": [np.nan],
                    "cluster_ids": [None],
                    "codebook_embeddings": [None],
                    "codebook_phrases": [None],
                    "vq_mass": [None],
                    "vq_inertia": [np.nan],
                    "vq_n_phrases": [np.nan],
                    "vq_spec": [None],
                },
                index=["corpus-0"],
            ),
            colspecs="cache",
        )
        engine = Compute({"compute": []}, compute_profile="restricted")
        walk_op = {
            "compute": {
                "function": "vq_walk_figure",
                "field": ["vq_spec"],
                "refresh": True,
                "row_args": {
                    "embeddings": "embeddings",
                    "cluster_ids": "cluster_ids",
                    "phrases": "phrases",
                    "vq_mass": "vq_mass",
                    "seed": "seed",
                    "vq_walk_speed": "vq_walk_speed",
                    "vq_walk_frames": "vq_walk_frames",
                    "vq_walk_subspace": "vq_walk_subspace",
                    "vq_walk_linger": "vq_walk_linger",
                },
            }
        }
        fit_op = {
            "compute": {
                "function": "subject_vq_fit",
                "field": list(VQ_FIT_FIELDS),
                "refresh": True,
                "row_args": {
                    "embeddings": "embeddings",
                    "phrases": "phrases",
                    "n_vq": "n_vq",
                    "seed": "seed",
                    "kmeans_n_init": "kmeans_n_init",
                    "kmeans_max_iter": "kmeans_max_iter",
                },
                "args": {"force_refit": True},
            }
        }

        engine.run(empty_frame, walk_op)
        assert empty_frame.get_value_column("vq_spec") == ""

        engine.run(empty_frame, fit_op)
        assert empty_frame.get_value_column("n_vq") == 16  # min(default 64, n=16)
        assert len(empty_frame.get_value_column("cluster_ids")) == 16

        engine.run(empty_frame, walk_op)
        spec_after = json.loads(empty_frame.get_value_column("vq_spec"))
        assert len(spec_after["frames"]) == 5
        assert "linger=on" in spec_after["layout"]["title"]["text"]
    finally:
        clear_registry()
        seeds_mod._SEEDS_LOADED = False


def test_vq_walk_and_embedding_matrix_accept_tall_pandas_series():
    import pandas as pd

    from vongole.functions.grain.transitions.helpers import as_embedding_matrix
    from vongole.functions.grain.vq import vq_walk_figure
    from vongole.functions.stores import named_store_status

    empty_series = pd.Series([], dtype=object)
    assert vq_walk_figure(embeddings=empty_series, cluster_ids=[]) == {"vq_spec": ""}

    rng = np.random.default_rng(7)
    tall_vecs = pd.Series(
        [rng.normal(size=4).astype(np.float32) for _ in range(12)],
        index=[f"p{i}" for i in range(12)],
    )
    tall_phrases = pd.Series([f"phrase {i}" for i in range(12)], index=tall_vecs.index)
    mat = as_embedding_matrix(tall_vecs)
    assert mat.shape == (12, 4)
    assert mat.dtype == np.float64

    out = vq_walk_figure(
        embeddings=tall_vecs,
        cluster_ids=[i % 3 for i in range(12)],
        phrases=tall_phrases,
        vq_walk_frames=4,
    )
    assert out["vq_spec"] != ""

    tall_df = pd.DataFrame({"embedding": tall_vecs, "phrase": tall_phrases})
    status = named_store_status(
        interface={
            "input": {"filename": "phrases.parquet", "index": "phrase_id"},
            "output": {
                "filename": "codebook.parquet",
                "index": "Name",
                "select": "corpus",
            },
        },
        data=tall_df,
    )
    assert status["input"]["n_rows"] == 12
    assert status["output"]["n_rows"] == 1

