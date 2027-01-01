"""CIP-000F phase 5: lynguine registers its own functions.

These use a small made-up package in place of lynguine, so that they do not need it.
"""

from __future__ import annotations

import dataclasses
import functools
import importlib
import subprocess
import sys

import pytest

from vongole import registry
from vongole.access import register_access_function
from vongole.claims import (
    claim_status,
    external_imports,
    load_manifest,
    make_claim,
    write_manifest,
)
from vongole.claims.determinism import skip_reason
from vongole.claims.policy import Policy, Requirement
from vongole.claims.policy_check import PolicyRefusal, check_components
from vongole.claims.policy_check import require_components
from vongole.evidence import (
    component_evidence_record,
    load_evidence_artefact,
    write_evidence_artefact,
)
from vongole.evidence import digest as digest_mod
from vongole.registry import (
    AdmissionError,
    Property,
    Spec,
    admitted_compute_entries,
    get_registry,
    register_component,
    set_access_namespace,
)
from vongole.seeds import load_seeds

PACKAGE = "made_up_engine"
LOCAL = "local-only"
FILES = {
    "__init__.py": "",
    "text.py": (
        "import json\n"
        "from . import helper\n"
        "from vongole.functions import numeric\n"
        "def shout(text, mark='!'):\n"
        "    from .late import suffix\n"
        "    return helper.upper(text) + mark + suffix()\n"
        "def with_engine(engine, text):\n"
        "    return text\n"
        "class Holder:\n"
        "    def method(self, text):\n"
        "        return text\n"
    ),
    "helper.py": f"import {PACKAGE}.deep\ndef upper(text):\n    return text.upper()\n",
    "deep.py": "import openai_like_package\n",
    "late.py": "def suffix():\n    return ''\n",
    "unrelated.py": "",
    "words.txt": "one\ntwo\n",
}
SPEC = Spec(
    inputs={"text": "string", "mark": "string"},
    outputs="string",
    effect="pure",
    properties=[
        Property("ends_with_mark", lambda text, mark, out: out.endswith(mark))
    ],
)
EXAMPLES = [{"text": "a", "mark": "?"}]


@pytest.fixture
def package(tmp_path, monkeypatch):
    """A made-up package in lynguine's place, with ``shout`` as a reserved name."""
    folder = tmp_path / PACKAGE
    folder.mkdir()
    for name, text in FILES.items():
        (folder / name).write_text(text)
    # Stands in for a third-party package.
    (tmp_path / "openai_like_package.py").write_text("")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(digest_mod, "ACCESS_PACKAGE", PACKAGE)
    monkeypatch.setattr(registry, "_ACCESS_NAMESPACE", registry._ACCESS_NAMESPACE)
    load_seeds()
    before = dict(registry._REGISTRY)
    set_access_namespace({"shout"})
    digest_mod._module_digest.cache_clear()
    yield folder
    registry._REGISTRY.clear()
    registry._REGISTRY.update(before)
    digest_mod._module_digest.cache_clear()
    for name in list(sys.modules):
        if digest_mod.in_package(name, PACKAGE) or name == "openai_like_package":
            del sys.modules[name]


def _text():
    return importlib.import_module(f"{PACKAGE}.text")


def _register(name="shout", **kwargs):
    kwargs.setdefault("implementation", _text().shout)
    return register_access_function(
        name, **{"spec": SPEC, "examples": EXAMPLES, **kwargs}
    )


def _record(**kwargs):
    """Run the examples, and return the evidence record that they give."""
    entry = _register(run_l1=True, **kwargs)
    impl = entry.primary()
    del registry._REGISTRY["shout"]
    return component_evidence_record(
        name="shout",
        implementation=impl.callable,
        spec=entry.spec,
        examples=EXAMPLES,
        gates=[
            {**dataclasses.asdict(e), "recorded": e.recorded.isoformat()}
            for e in impl.evidence
        ],
        data_files=impl.data_files,
    )


def _edit(package, name):
    with (package / name).open("a") as stream:
        stream.write("\n# edited\n")
    digest_mod._module_digest.cache_clear()


def _claim(name=LOCAL):
    return make_claim("shout", name, basis="declared", author="A. Person")


def _policy(mode="report"):
    return Policy("p", "1", mode, (Requirement(LOCAL, ("declared",)),))


# --- Registering --------------------------------------------------------------


def test_registers_with_its_own_stored_evidence(package, tmp_path):
    path = tmp_path / "evidence.json"
    write_evidence_artefact({"shout": _record()}, path=path)
    stored = load_evidence_artefact(path)["components"]["shout"]
    entry = _register(stored=stored)
    assert get_registry()["shout"] is entry
    assert entry.access
    assert entry.highest_evidence_level() == "L1"
    assert entry.primary().evidence_problem == ""


def test_a_failing_property_raises(package):
    spec = dataclasses.replace(
        SPEC, properties=[Property("never", lambda text, mark, out: False)]
    )
    with pytest.raises(AdmissionError, match="never"):
        _register(spec=spec, run_l1=True)
    assert "shout" not in get_registry()


def test_function_from_another_package_is_refused(package):
    from vongole.functions import numeric

    for function in (numeric.add, functools.reduce):
        with pytest.raises(AdmissionError, match="not in 'made_up_engine'"):
            _register(implementation=function)


def test_package_with_a_similar_name_is_refused(package, monkeypatch):
    shout = _text().shout
    monkeypatch.setattr(shout, "__module__", f"{PACKAGE}_other.text")
    with pytest.raises(AdmissionError, match="not in"):
        _register(implementation=shout)


def test_code_from_elsewhere_under_a_borrowed_module_name_is_refused(package):
    def shout(text, mark="!"):
        return text

    shout.__module__ = f"{PACKAGE}.text"
    with pytest.raises(AdmissionError, match="is not part of the source"):
        _register(implementation=shout)


def test_name_that_is_not_reserved_is_refused(package):
    with pytest.raises(AdmissionError, match="not a name reserved"):
        _register("whisper")


def test_a_name_registers_once(package):
    _register()
    with pytest.raises(AdmissionError, match="already admitted"):
        _register()


def test_functions_that_take_the_engine_are_refused(package):
    with pytest.raises(AdmissionError, match="given the engine"):
        _register(context=True)
    # Even if lynguine's list does not say so.
    spec = dataclasses.replace(SPEC, inputs={"text": "string"})
    with pytest.raises(AdmissionError, match=r"needs \['engine'\]"):
        _register(implementation=_text().with_engine, spec=spec)


def test_bound_methods_are_refused(package):
    with pytest.raises(AdmissionError, match="bound methods"):
        _register(implementation=_text().Holder().method)


def test_the_usual_route_still_refuses_both(package):
    kwargs = {"spec": SPEC, "examples": EXAMPLES}
    with pytest.raises(AdmissionError, match="outside the import allowlist"):
        register_component("whisper", implementation=_text().shout, **kwargs)
    from vongole.functions import numeric

    with pytest.raises(AdmissionError, match="shadows lynguine"):
        register_component(
            "shout",
            spec=Spec({"a": "number", "b": "number"}, "number", "pure"),
            implementation=numeric.add,
        )


# --- Digests ------------------------------------------------------------------


def test_digest_covers_imports_within_the_package(package):
    covered = set(digest_mod._covered_sources(f"{PACKAGE}.text"))
    names = {f"{PACKAGE}.{n}" for n in ("text", "helper", "deep", "late")}
    assert names <= covered
    assert "vongole.functions.numeric" in covered
    assert f"{PACKAGE}.unrelated" not in covered


@pytest.mark.parametrize("name", ["text.py", "deep.py", "late.py", "words.txt"])
def test_an_edit_makes_claims_and_evidence_stale(package, name):
    stored = _record(data_files=["words.txt"])
    _register(stored=stored, data_files=["words.txt"])
    claim = _claim()
    assert claim_status("shout", claim).state == "current"
    _edit(package, name)
    assert claim_status("shout", claim).state == "stale"
    del registry._REGISTRY["shout"]
    entry = _register(stored=stored, data_files=["words.txt"])
    assert entry.highest_evidence_level() == "L0"
    assert "record it again in made_up_engine" in entry.primary().evidence_problem


def test_other_edits_change_nothing(package):
    _register()
    claim = _claim()
    _edit(package, "unrelated.py")
    _edit(package, "words.txt")  # Not named when it was registered.
    assert claim_status("shout", claim).state == "current"


@pytest.mark.parametrize("name", ["missing.txt", "../openai_like_package.py", "."])
def test_data_file_must_be_a_file_in_the_package(package, name):
    with pytest.raises(AdmissionError, match="is not a file in"):
        _register(data_files=[name])


def test_a_data_file_removed_later_makes_claims_stale(package):
    _register(data_files=["words.txt"])
    claim = _claim()
    (package / "words.txt").unlink()
    assert claim_status("shout", claim).state == "stale"


def test_import_check_leaves_out_the_package_itself(package):
    # numpy comes from vongole.functions.numeric.
    imported = {i.imported for i in external_imports(f"{PACKAGE}.text")}
    assert imported == {"openai_like_package", "numpy"}


# --- Evidence that is missing or out of date ----------------------------------


@pytest.mark.parametrize(
    "change",
    [
        None,
        {"implementation_sha256": "0" * 64},
        {"spec_version": "0"},
        {"examples_sha256": "0" * 64},
        {"module": "elsewhere"},
        {"gates": []},
        {"gates": [{"level": "L1", "recorded": "not a date"}]},
    ],
)
def test_registers_but_fails_a_policy(package, change):
    stored = None if change is None else {**_record(), **change}
    entry = _register(stored=stored)
    assert entry.primary().callable("a") == "A!"
    assert entry.highest_evidence_level() == "L0"
    assert entry.primary().evidence_problem
    [result] = check_components(["shout"], _policy(), [{"shout": (_claim(),)}])
    assert [f.kind for f in result.failures] == ["evidence"]
    assert entry.primary().evidence_problem in result.failures[0].message


# --- Policies and the rest of vongole -----------------------------------------


def test_policy_check_uses_the_callers_manifest(package, tmp_path):
    _register(stored=_record())
    path = tmp_path / "claims.json"
    write_manifest({"shout": (_claim(),)}, path)
    manifests = [load_manifest(path)]
    [result] = require_components(["shout"], _policy("enforce"), manifests)
    assert result.passed
    [result] = check_components(["shout"], _policy(), [{}])
    assert [f.kind for f in result.failures] == ["no-claim"]


def test_unregistered_name_still_fails_as_lynguines(package):
    [result] = check_components(["shout"], _policy(), [{}])
    assert [f.kind for f in result.failures] == ["lynguine"]
    with pytest.raises(PolicyRefusal, match="has not been registered"):
        require_components(["shout"], _policy("enforce"), [{}])


def test_package_versions_leave_out_the_functions_own_package(package, monkeypatch):
    _register(stored=_record())
    claim = _claim()
    assert PACKAGE in claim.packages
    older = dataclasses.replace(claim, packages={**claim.packages, PACKAGE: "0.1"})
    policy = Policy(
        "p", "1", "report", (Requirement(LOCAL, ("declared",), match_packages=True),)
    )
    [result] = check_components(["shout"], policy, [{"shout": (older,)}])
    assert result.passed


def test_not_offered_to_lynguine_a_second_time(package):
    before = [e["name"] for e in admitted_compute_entries()]
    _register(stored=_record())
    assert [e["name"] for e in admitted_compute_entries()] == before


def test_not_treated_as_a_seed(package):
    _register()
    assert "not one of vongole's seeds" in skip_reason("shout")


def test_registering_does_not_change_argument_types(package):
    compute = pytest.importorskip("vongole.assess.compute")
    engine = compute.Compute.__new__(compute.Compute)
    engine._compute_profile = "restricted"
    _register()
    assert engine.resolve_arg_types("shout") is None
    assert engine.resolve_arg_types("add")


def test_vongole_does_not_import_lynguine():
    code = (
        "import sys; import vongole.access, vongole.claims.policy_check; "
        "from vongole import load_seeds; load_seeds(); "
        "assert not any(m.split('.')[0] == 'lynguine' for m in sys.modules)"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
