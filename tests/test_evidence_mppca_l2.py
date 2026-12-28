"""MPPCA L2 evidence is recorded only when the core property checks pass."""

from __future__ import annotations

import dataclasses
import json
import subprocess
import sys

import pytest

import vongole.evidence as evidence_mod
import vongole.seeds as seeds_mod
from vongole.evidence import (
    MPPCA_CORE_L2_COMPONENTS,
    MPPCA_CORE_PROPERTIES_GATE_ID,
    load_evidence_artefact,
    mppca_core,
    mppca_core_properties_artefact,
)
from vongole.evidence import digest as digest_mod
from vongole.functions.grain import mppca
from vongole.registry import AdmissionError, clear_registry, get_registry
from vongole.seeds import load_seeds


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    def reset():
        clear_registry()
        seeds_mod._SEEDS_LOADED = False
        digest_mod._module_digest.cache_clear()

    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    reset()
    yield
    reset()


@pytest.fixture
def reverify_path(monkeypatch, tmp_path):
    """Regenerate evidence into a temporary file."""
    path = tmp_path / "seeds.json"
    monkeypatch.setenv("VONGOLE_REVERIFY_L1", "1")
    monkeypatch.setattr(evidence_mod, "default_evidence_path", lambda: path)
    return path


def _l2_gates(record):
    return [g for g in record["gates"] if g["level"] == "L2"]


def test_reverify_records_l2_after_running_every_check(monkeypatch, reverify_path):
    ran = []

    def counted(name, check):
        def run():
            check()
            ran.append(name)

        return run

    checks = {name: counted(name, c) for name, c in mppca_core.CHECKS.items()}
    monkeypatch.setattr(mppca_core, "CHECKS", checks)
    load_seeds()

    assert ran == list(checks) * len(MPPCA_CORE_L2_COMPONENTS)
    components = json.loads(reverify_path.read_text())["components"]
    with_l2 = {name for name, record in components.items() if _l2_gates(record)}
    assert with_l2 == MPPCA_CORE_L2_COMPONENTS
    for name in with_l2:
        (gate,) = _l2_gates(components[name])
        assert gate["gate_id"] == MPPCA_CORE_PROPERTIES_GATE_ID
        assert gate["artefact"] == mppca_core_properties_artefact()


def test_broken_core_property_prevents_l2(monkeypatch, reverify_path):
    real_fit = mppca.mppca_fit

    def pi_not_mean_of_r(*args, **kwargs):
        fit = real_fit(*args, **kwargs)
        return dataclasses.replace(fit, pi=fit.pi[::-1])

    monkeypatch.setattr(mppca, "mppca_fit", pi_not_mean_of_r)
    reverify_path.write_text("previous evidence")
    with pytest.raises(
        AdmissionError,
        match=r"mppca-core-properties.*'subject_grain_\w+'.*pi is not the mean of R",
    ):
        load_seeds()
    assert reverify_path.read_text() == "previous evidence"
    assert not MPPCA_CORE_L2_COMPONENTS & set(get_registry())


@pytest.mark.parametrize("check_name", mppca_core.CHECKS)
def test_any_failing_check_prevents_l2(monkeypatch, check_name):
    def fail():
        raise AssertionError("property does not hold")

    # The other checks are covered above, so skip their work here.
    checks = {name: lambda: None for name in mppca_core.CHECKS}
    monkeypatch.setattr(mppca_core, "CHECKS", {**checks, check_name: fail})
    with pytest.raises(AdmissionError) as err:
        evidence_mod.verify_mppca_core_properties("subject_grain_fit")
    assert check_name in str(err.value)


def test_checks_still_fail_without_assert_statements():
    """``python -O`` removes ``assert``."""
    code = (
        "import dataclasses\n"
        "from vongole.evidence import verify_mppca_core_properties\n"
        "from vongole.functions.grain import mppca\n"
        "from vongole.registry import AdmissionError\n"
        "real = mppca.mppca_fit\n"
        "def broken(*a, **k):\n"
        "    fit = real(*a, **k)\n"
        "    return dataclasses.replace(fit, pi=fit.pi * 2)\n"
        "mppca.mppca_fit = broken\n"
        "try:\n"
        "    verify_mppca_core_properties('subject_grain_fit')\n"
        "except AdmissionError:\n"
        "    print('refused')\n"
    )
    result = subprocess.run(
        [sys.executable, "-O", "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "refused"


@pytest.mark.parametrize(
    "stale",
    [
        # As recorded before the checks were run.
        {"gate_version": "1", "artefact": "tests/test_cip0005_phase1_mppca.py"},
        {"artefact": f"vongole.evidence.mppca_core@sha256:{'0' * 64}"},
        {"gate_version": "1"},
    ],
)
def test_stale_l2_record_is_refused(monkeypatch, stale):
    artefact = json.loads(json.dumps(load_evidence_artefact()))
    (gate,) = _l2_gates(artefact["components"]["subject_grain_fit"])
    gate.update(stale)
    monkeypatch.setattr(evidence_mod, "load_evidence_artefact", lambda: artefact)
    with pytest.raises(AdmissionError, match="'subject_grain_fit'.*different version"):
        load_seeds()


def test_editing_the_checks_changes_the_artefact(monkeypatch):
    before = mppca_core_properties_artefact()
    target = digest_mod._PACKAGE_ROOT / "evidence" / "mppca_core.py"
    original = digest_mod._read_source
    monkeypatch.setattr(
        digest_mod,
        "_read_source",
        lambda path: original(path) + ("\n# edited\n" if path == target else ""),
    )
    digest_mod._module_digest.cache_clear()
    assert mppca_core_properties_artefact() != before


def test_default_load_runs_no_checks(monkeypatch):
    def fail():
        raise AssertionError("checks must not run")

    monkeypatch.setattr(mppca_core, "CHECKS", {"fail": fail})
    load_seeds()
    for name in MPPCA_CORE_L2_COMPONENTS:
        assert get_registry()[name].highest_evidence_level() == "L2"
