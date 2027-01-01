"""Staged candidate compute tests (CIP-000A / REQ-0005)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from vongole.__main__ import main as cli_main
from vongole.assess.compute import (
    PROFILE_DEVELOPMENT,
    PROFILE_RESTRICTED,
    PROFILE_UNRESTRICTED,
    Compute,
)
from vongole.candidates import (
    candidate,
    candidate_compute_entries,
    clear_candidates,
    format_candidates_report,
    get_candidates,
    load_candidate_paths,
    resolve_internal_candidate,
)
from vongole.harness import (
    available_names,
    make_development_compute,
    make_restricted_compute,
)
from vongole.registry import (
    AdmissionError,
    Property,
    Spec,
    admitted_compute_entries,
    clear_registry,
    get_registry,
    register_component,
)


@pytest.fixture(autouse=True)
def _clean_state():
    clear_candidates()
    clear_registry()
    import vongole.seeds as seeds_mod

    seeds_mod._SEEDS_LOADED = False
    yield
    clear_candidates()
    clear_registry()
    seeds_mod._SEEDS_LOADED = False


def test_candidate_never_in_admitted_registry_or_entries():
    spec = Spec(inputs={"x": "int"}, outputs={"y": "int"}, effect="pure")

    @candidate("trial_double", spec, note="local trial")
    def trial_double(x: int) -> dict[str, int]:
        return {"y": x * 2}

    assert "trial_double" in get_candidates()
    assert "trial_double" not in get_registry()
    for min_level in ("L0", "L1", "L2"):
        admitted_names = {
            e["name"] for e in admitted_compute_entries(minimum_level=min_level)
        }
        assert "trial_double" not in admitted_names


def test_restricted_and_unrestricted_fail_closed_with_candidate_error(tmp_path: Path):
    pkg = tmp_path / "_compute"
    pkg.mkdir()
    (pkg / "trial.py").write_text(
        "from vongole.candidates import candidate, Spec\n"
        "@candidate('trial_only_fn', Spec(inputs={'x': 'int'}, outputs='int', effect='pure'))\n"
        "def trial_only_fn(x: int) -> int:\n"
        "    return x + 1\n",
        encoding="utf-8",
    )
    load_candidate_paths(["_compute"], project_root=tmp_path)

    restricted = make_restricted_compute()
    assert "trial_only_fn" not in available_names(restricted)
    with pytest.raises(
        ValueError,
        match=r"'trial_only_fn' is a candidate \(origin '_compute/trial\.py'\), not admitted",
    ):
        restricted.gcf_("trial_only_fn", data=None)

    unrestricted = Compute({}, compute_profile=PROFILE_UNRESTRICTED)
    assert "trial_only_fn" not in available_names(unrestricted)
    with pytest.raises(
        ValueError,
        match=r"'trial_only_fn' is a candidate.*available only under compute_profile='development'",
    ):
        unrestricted.gcf_("trial_only_fn", data=None)


def test_shadowing_rejected_at_declaration():
    spec = Spec(inputs={"x": "int"}, outputs="int", effect="pure")

    class Holder:
        def bound(self, x: int) -> int:
            return x

    with pytest.raises(AdmissionError, match="bound methods"):
        candidate("not_bound_ok", spec)(Holder().bound)

    with pytest.raises(AdmissionError, match="admitted vongole"):

        @candidate("word_count", spec)
        def _bad_vongole(x: int) -> int:
            return x

    with pytest.raises(AdmissionError, match="lynguine access"):

        @candidate("today", spec)
        def _bad_access(x: int) -> int:
            return x


def test_signature_mismatch_rejected_at_l0():
    spec = Spec(inputs={"expected_arg": "int"}, outputs="int", effect="pure")
    with pytest.raises(AdmissionError, match="expected_arg"):

        @candidate("bad_sig_candidate", spec)
        def _bad_sig(other_arg: int) -> int:
            return other_arg


def test_path_confinement_refuses_escape_and_external_symlink(tmp_path: Path):
    project = tmp_path / "study"
    project.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    outside_py = outside / "evil.py"
    outside_py.write_text("X = 1\n", encoding="utf-8")

    with pytest.raises(ValueError, match="outside project root"):
        load_candidate_paths(["../outside"], project_root=project)

    with pytest.raises(ValueError, match="outside project root"):
        load_candidate_paths([str(outside)], project_root=project)

    cand_dir = project / "_compute"
    cand_dir.mkdir()
    os.symlink(outside_py, cand_dir / "linked.py")
    with pytest.raises(ValueError, match="outside project root"):
        load_candidate_paths(["_compute"], project_root=project)


def test_interface_cannot_escalate_to_development_or_set_candidate_paths():
    with pytest.raises(
        ValueError, match="compute_profile='development' cannot be enabled"
    ):
        Compute({"compute_profile": "development"})

    with pytest.raises(ValueError, match="candidate_paths cannot be set in interface"):
        Compute({"candidate_paths": ["_compute"]}, compute_profile=PROFILE_DEVELOPMENT)

    with pytest.raises(
        ValueError, match="only valid when compute_profile='development'"
    ):
        Compute({}, compute_profile=PROFILE_RESTRICTED, candidate_paths=["_compute"])


def test_development_resolves_candidates_coerces_types_and_tracks_usage(tmp_path: Path):
    cand_dir = tmp_path / "_compute"
    cand_dir.mkdir()
    (cand_dir / "math_cand.py").write_text(
        "from vongole.candidates import candidate, Spec\n"
        "@candidate(\n"
        "    'scale_offset',\n"
        "    Spec(inputs={'x': 'int', 'offset': 'int'}, outputs={'out': 'int'}, effect='pure'),\n"
        "    note='scale and offset',\n"
        ")\n"
        "def scale_offset(x: int, offset: int = 5) -> dict[str, int]:\n"
        "    return {'out': x * 2 + offset}\n",
        encoding="utf-8",
    )

    dev = make_development_compute(
        candidate_paths=["_compute"],
        project_root=tmp_path,
    )
    assert dev.compute_profile == PROFILE_DEVELOPMENT
    assert "scale_offset" in available_names(dev)
    assert dev.resolve_arg_types("scale_offset") == {"x": "int", "offset": "int"}
    assert dev.candidates_used() == []

    fn = dev.gcf_("scale_offset", data=None)
    # CIP-000B missing-scalar omission applies to candidates too: offset=None -> default 5.
    assert fn(None, args={"x": 3, "offset": None}) == {"out": 11}
    assert dev.candidates_used() == ["scale_offset"]


def test_internal_lookup_consults_candidates_only_under_development(tmp_path: Path):
    cand_dir = tmp_path / "_compute"
    cand_dir.mkdir()
    (cand_dir / "grain_figs.py").write_text(
        "from vongole.candidates import candidate, Spec\n"
        "@candidate(\n"
        "    'trial_figure_spec',\n"
        "    Spec(inputs={'focus': 'int'}, outputs='mapping', effect='pure'),\n"
        ")\n"
        "def trial_figure_spec(focus: int = 0, **_kwargs):\n"
        "    return {'data': [{'focus': focus}], 'layout': {'title': 'candidate'}}\n",
        encoding="utf-8",
    )

    # A placeholder for a builder that is not in vongole, and an admitted component
    # that calls it internally.
    def placeholder(**kwargs) -> dict[str, object]:
        cand = resolve_internal_candidate("trial_figure_spec")
        return cand(**kwargs) if cand is not None else {}

    def admitted_caller(focus: int = 0) -> dict[str, object]:
        return {"uq_spec": placeholder(focus=focus)}

    admitted_caller.__module__ = "vongole.functions.grain"
    register_component(
        "admitted_uq_caller",
        spec=Spec(
            inputs={"focus": "int"},
            outputs={"uq_spec": "mapping"},
            effect="pure",
            properties=(Property("is_map", lambda focus, out: isinstance(out, dict)),),
        ),
        implementation=admitted_caller,
        examples=[{"focus": 0}],
        run_l1=True,
    )

    dev = make_development_compute(
        candidate_paths=["_compute"],
        project_root=tmp_path,
    )
    # Direct call outside a development compute execution stays stubbed ({}).
    assert placeholder(focus=2) == {}

    # Inside a development compute invocation of an ADMITTED component,
    # the internal stub delegates to the candidate and records usage.
    runner = dev.gcf_("admitted_uq_caller", data=None)
    result = runner(None, args={"focus": 2})
    assert result == {
        "uq_spec": {"data": [{"focus": 2}], "layout": {"title": "candidate"}}
    }
    assert dev.candidates_used() == ["trial_figure_spec"]

    # Under restricted, even with the candidate still in _CANDIDATES, stub returns {}.
    restricted = make_restricted_compute()
    restricted_runner = restricted.gcf_("admitted_uq_caller", data=None)
    assert restricted_runner(None, args={"focus": 2}) == {"uq_spec": {}}
    assert restricted.candidates_used() == []


def test_promotion_rejects_lingering_candidate_as_shadow():
    spec = Spec(
        inputs={"x": "int"},
        outputs="int",
        effect="pure",
        properties=(Property("positive", lambda x, out: out >= x),),
    )

    @candidate("promotable_fn", spec, load_seed_components=False)
    def local_promotable(x: int) -> int:
        return x + 1

    # Simulate promotion into a vongole.* module under the same YAML-callable name.
    def vongole_admitted_body(x: int) -> int:
        return x + 1

    vongole_admitted_body.__module__ = "vongole.functions.numeric"
    register_component(
        "promotable_fn",
        spec=spec,
        implementation=vongole_admitted_body,
        examples=[{"x": 1}],
        run_l1=True,
    )

    with pytest.raises(AdmissionError, match="shadows an admitted vongole"):
        candidate_compute_entries()

    with pytest.raises(AdmissionError, match="shadows an admitted vongole"):

        @candidate("promotable_fn", spec, load_seed_components=False)
        def _redeclare(x: int) -> int:
            return x + 1


def test_candidates_report_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    cand_dir = tmp_path / "_compute"
    cand_dir.mkdir()
    (cand_dir / "sample.py").write_text(
        "from vongole.candidates import candidate, Spec\n"
        "@candidate(\n"
        "    'report_demo',\n"
        "    Spec(inputs={'text': 'str'}, outputs={'n': 'int'}, effect='pure'),\n"
        "    note='demo candidate for report',\n"
        ")\n"
        "def report_demo(text: str) -> dict[str, int]:\n"
        "    return {'n': len(text)}\n",
        encoding="utf-8",
    )

    rc = cli_main(["candidates", "report", "--root", str(tmp_path)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Candidates loaded: 1" in out
    assert "report_demo (origin: _compute/sample.py)" in out
    assert "move implementation to a vongole.* module" in out
    assert "declare non-empty Spec.properties" in out
    assert "supply L1 examples and record stored L1 evidence" in out
    assert format_candidates_report([]) == "No candidates loaded."


def test_load_candidate_paths_reloads_cleanly_from_different_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cand_dir = tmp_path / "_compute_reload"
    cand_dir.mkdir()
    (cand_dir / "__init__.py").write_text(
        "from vongole.candidates import candidate, Spec\n"
        "@candidate(\n"
        "    'reload_demo',\n"
        "    Spec(inputs={'x': 'scalar'}, outputs='scalar', effect='pure'),\n"
        ")\n"
        "def reload_demo(x=1):\n"
        "    return x\n",
        encoding="utf-8",
    )
    sub_dir = tmp_path / "stage"
    sub_dir.mkdir()

    load_candidate_paths(["_compute_reload"], project_root=tmp_path)
    monkeypatch.chdir(sub_dir)
    entries = load_candidate_paths(["_compute_reload"], project_root=tmp_path)
    assert any(e.name == "reload_demo" for e in entries)
