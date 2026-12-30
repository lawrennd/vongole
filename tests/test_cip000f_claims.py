"""CIP-000F: claims, their manifest, and the import check."""

from __future__ import annotations

import dataclasses
import json

import pytest

import vongole.claims as claims_mod
from vongole.__main__ import main
from vongole.claims import (
    ClaimError,
    ClaimStatus,
    claim_status,
    current_claims,
    load_manifest,
    make_claim,
    reaffirm,
    spec_digest,
    with_claim,
    write_manifest,
)
from vongole.claims import determinism
from vongole.claims.import_check import LLM_CLIENTS, llm_client_imports
from vongole.evidence import digest as digest_mod
from vongole.registry import Property, Spec, clear_registry, get_registry
from vongole.seeds import load_seeds

NO_AI = "no-generative-ai"
FLAGGED = {
    "llm_chat",
    "llm_classify",
    "llm_classify_grounds",
    "llm_complete",
    "llm_embed",
    "llm_embed_extraction_phrases",
    "llm_extract",
    "llm_extract_phrases",
    "llm_summarise",
    "subject_grain_name_focus_topic",
    "merge_phrase_lists",
    "segment_dialogue_units",
}


@pytest.fixture(autouse=True)
def _seeds(monkeypatch):
    monkeypatch.delenv("VONGOLE_REVERIFY_L1", raising=False)
    clear_registry()
    load_seeds()
    yield
    clear_registry()


@pytest.fixture
def edit_source(monkeypatch):
    """Make a module appear edited, without touching its file."""

    def edit(relative_path: str, extra: str = "\n# edited\n") -> None:
        target = digest_mod._PACKAGE_ROOT / relative_path
        assert target.is_file()
        original = digest_mod._read_source
        monkeypatch.setattr(
            digest_mod,
            "_read_source",
            lambda path: original(path) + (extra if path == target else ""),
        )
        digest_mod._module_digest.cache_clear()

    yield edit
    digest_mod._module_digest.cache_clear()


def _declared(component="add", name="local-only", **kwargs):
    return make_claim(component, name, basis="declared", author="A. Person", **kwargs)


def _reviewed(component="add", name="local-only", note="Read it."):
    return make_claim(
        component, name, basis="reviewed", author="A", reviewer="R", note=note
    )


# --- Claims ---


def test_claim_records_who_when_and_versions():
    claim = _declared()
    assert claim.author == "A. Person"
    assert len(claim.date) == 10
    assert {"python", "vongole", "numpy"} <= set(claim.packages)
    assert claim_status("add", claim) == ClaimStatus("add", claim, "current")


def test_reviewer_may_be_the_author():
    claim = make_claim("add", "local-only", basis="reviewed", author="A", reviewer="A")
    assert claim.reviewer == claim.author == "A"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"basis": "proved"}, "unknown basis"),
        ({"basis": "enforced"}, "reserved"),
        ({"basis": "reviewed"}, "needs a reviewer"),
        ({"reviewer": "R"}, "cannot have a reviewer"),
        ({"basis": "tested"}, "needs a check"),
        ({"check": {"id": "x", "version": "1"}}, "cannot have a check"),
        ({"author": " "}, "author is missing"),
        ({"date": "28/12/2026"}, "YYYY-MM-DD"),
        ({"date": "20261228"}, "YYYY-MM-DD"),
        ({"implementation_sha256": "abc"}, "not a SHA-256"),
        ({"name": "no-genrative-ai"}, "unknown claim"),
        ({"name": "example/approved"}, "unknown claim"),
        ({"name": "example.org/"}, "unknown claim"),
        ({"packages": {"numpy": 2}}, "packages"),
        ({"note": None}, "note must be a string"),
    ],
)
def test_unacceptable_claims_are_refused(changes, message):
    with pytest.raises(ClaimError, match=message):
        dataclasses.replace(_declared(), **changes)


def test_organisation_claim_is_accepted():
    claim = _declared(name="example.org/approved-for-exams")
    assert claim_status("add", claim).state == "current"


def test_unknown_component_is_refused():
    with pytest.raises(ClaimError, match="not an admitted component"):
        _declared("no_such_component")


# --- Staleness ---


def test_code_change_makes_a_claim_stale(edit_source):
    manifest = with_claim({}, "add", _declared())
    assert len(current_claims("add", manifest)) == 1
    edit_source("functions/numeric.py")
    status = claim_status("add", manifest["add"][0])
    assert (status.state, status.reason) == (
        "stale",
        "code changed since the claim was made",
    )
    assert current_claims("add", manifest) == ()


def test_spec_change_makes_a_claim_stale():
    claim = _declared()
    entry = get_registry()["add"]
    entry.spec = dataclasses.replace(entry.spec, version="2")
    assert claim_status("add", claim).reason.startswith("spec changed")


def test_removed_component_makes_a_claim_stale():
    claim = _declared()
    clear_registry()
    assert claim_status("add", claim).reason == "component is not admitted"


def test_claims_do_not_affect_loading(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("claims were read")

    monkeypatch.setattr(claims_mod, "load_manifest", refuse)
    monkeypatch.setattr(claims_mod, "claim_status", refuse)
    clear_registry()
    load_seeds()
    assert get_registry()["add"].primary().callable(2, 3) == 5


def test_spec_digest_covers_what_is_declared():
    spec = Spec(
        inputs={"a": "int", "b": "int"},
        outputs={"x": "int"},
        effect="pure",
        properties=[Property("p", lambda **_: True)],
    )
    base = spec_digest(spec)
    for change in (
        {"inputs": {"a": "int"}},
        {"outputs": "int"},
        {"effect": "read-io"},
        {"arg_modes": ("args",)},
        {"extra": "nlp"},
        {"version": "2"},
        {"properties": [Property("q", lambda **_: True)]},
    ):
        assert spec_digest(dataclasses.replace(spec, **change)) != base, change
    # Order, and the code of a property, are not part of what is declared.
    for change in (
        {"inputs": {"b": "int", "a": "int"}},
        {"arg_modes": ("row_args", "args")},
        {"properties": [Property("p", lambda **_: False)]},
    ):
        assert spec_digest(dataclasses.replace(spec, **change)) == base, change


# --- Manifest ---


def test_components_that_generate_text_do_not_claim_otherwise():
    generative = {
        "llm_chat",
        "llm_classify",
        "llm_classify_grounds",
        "llm_complete",
        "llm_extract",
        "llm_extract_phrases",
        "llm_summarise",
        "subject_grain_name_focus_topic",
    }
    manifest = load_manifest()
    assert manifest
    for name in generative:
        assert NO_AI not in {claim.name for claim in manifest.get(name, ())}


def test_packaged_manifest_is_valid_and_has_no_refused_claims():
    assert not [
        status
        for status in claims_mod.manifest_status(load_manifest())
        if status.state == "refused"
    ]


def test_manifest_round_trip(tmp_path):
    path = tmp_path / "manifest.json"
    manifest = with_claim({}, "sum", _reviewed("sum", note="Très simple."))
    manifest = with_claim(manifest, "add", _declared())
    manifest = with_claim(manifest, "add", _declared(name=NO_AI))
    write_manifest(manifest, path)
    loaded = load_manifest(path)
    assert loaded["sum"] == manifest["sum"]
    assert {c.name for c in loaded["add"]} == {NO_AI, "local-only"}
    before = path.read_bytes()
    write_manifest(loaded, path)
    assert path.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["manifest.json"]


def test_same_name_and_basis_replaces():
    manifest = with_claim({}, "add", _declared(note="first"))
    manifest = with_claim(manifest, "add", _declared(note="second"))
    assert [c.note for c in manifest["add"]] == ["second"]


def _raw(**changes):
    return {**_declared().to_dict(), **changes}


@pytest.mark.parametrize(
    ("components", "message"),
    [
        (lambda: {"add": [_raw(), _raw(name="nope")]}, "'add', claim 1: unknown claim"),
        (lambda: {"add": [_raw(extra=1)]}, r"'add', claim 0: unknown fields \['extra'"),
        (lambda: {"add": [{"name": "local-only"}]}, "'add', claim 0: missing fields"),
        (lambda: {"add": ["x"]}, "'add', claim 0: expected a mapping"),
        (lambda: {"add": _raw()}, "'add' must hold a list"),
        (lambda: {"add": [_raw(), _raw()]}, "'add' has more than one"),
        (lambda: [], "'components' must be a mapping"),
    ],
)
def test_malformed_manifest_names_the_entry(tmp_path, components, message):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"format_version": 1, "components": components()}))
    with pytest.raises(ClaimError, match=message):
        load_manifest(path)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("not json", "Cannot read"),
        ('{"format_version": 2, "components": {}}', "Unsupported"),
        ('{"components": {}}', "expected only"),
        ('{"format_version": 1, "components": {"add": [], "add": []}}', "repeated"),
    ],
)
def test_malformed_file_is_refused(tmp_path, text, message):
    path = tmp_path / "manifest.json"
    path.write_text(text)
    with pytest.raises(ClaimError, match=message):
        load_manifest(path)


# --- Import check ---


def test_flagged_components():
    flagged = {
        name
        for name, entry in get_registry().items()
        if llm_client_imports(entry.primary().callable.__module__)
    }
    assert flagged == FLAGGED


def test_flagged_claim_needs_a_review_and_a_note():
    # llm_embed calls the client but generates nothing.
    with pytest.raises(ClaimError, match="functions.llm line .* imports openai"):
        _declared("llm_embed", NO_AI)
    with pytest.raises(ClaimError, match="must be reviewed, with a note"):
        _reviewed("llm_embed", NO_AI, note=" ")
    claim = _reviewed("llm_embed", NO_AI, note="Embeddings only.")
    assert claim_status("llm_embed", claim).state == "current"


def test_flag_applies_only_to_generative_ai():
    assert _declared("merge_phrase_lists", "local-only")


def test_hand_edited_claim_that_is_flagged_is_refused():
    reviewed = _reviewed("llm_complete", NO_AI, note="Wrong.")
    edited = dataclasses.replace(reviewed, basis="declared", reviewer=None)
    assert claim_status("llm_complete", edited).state == "refused"
    assert current_claims("llm_complete", {"llm_complete": (edited,)}) == ()


@pytest.mark.parametrize(
    ("source", "flagged"),
    [
        ("def f():\n    import anthropic\n", True),
        ("from google import genai\n", True),
        ("from google.cloud import storage\n", False),
        ("import openai.types as t\n", True),
        ("import openair\n", False),
        ("text = 'import openai'\n", False),
    ],
)
def test_import_forms(edit_source, source, flagged):
    edit_source("functions/numeric.py", "\n" + source)
    assert bool(llm_client_imports("vongole.functions.numeric")) is flagged


def test_client_list_is_tidy():
    assert len(set(LLM_CLIENTS)) == len(LLM_CLIENTS)


# --- Renewing ---


def test_reaffirm_renews_only_what_is_named(edit_source):
    manifest = with_claim({}, "add", _declared(note="Simple sum."))
    manifest = with_claim(manifest, "sum", _declared("sum"))
    edit_source("functions/numeric.py")
    after, renewed = reaffirm(manifest, ["add"], author="B. Person")
    assert [(name, claim.author) for name, claim in renewed] == [("add", "B. Person")]
    assert renewed[0][1].note == "Simple sum."
    assert len(current_claims("add", after)) == 1
    assert claim_status("sum", after["sum"][0]).state == "stale"


def test_reaffirm_needs_a_reviewer_to_stay_reviewed(edit_source):
    manifest = with_claim({}, "add", _reviewed())
    edit_source("functions/numeric.py")
    after, _ = reaffirm(manifest, ["add"], author="B")
    assert [(c.basis, c.reviewer) for c in after["add"]] == [("declared", None)]
    after, _ = reaffirm(manifest, ["add"], author="B", reviewer="C")
    assert [(c.basis, c.reviewer) for c in after["add"]] == [("reviewed", "C")]


def test_reaffirm_refuses_to_drop_a_review_onto_a_declared_claim(edit_source):
    manifest = with_claim({}, "add", _reviewed())
    manifest = with_claim(manifest, "add", _declared())
    edit_source("functions/numeric.py")
    with pytest.raises(ClaimError, match="name a reviewer"):
        reaffirm(manifest, ["add"], author="B")


def test_reaffirm_refuses_nothing_to_do():
    manifest = with_claim({}, "add", _declared())
    with pytest.raises(ClaimError, match="no stale claims"):
        reaffirm(manifest, ["add"], author="B")
    with pytest.raises(ClaimError, match="Name the components"):
        reaffirm(manifest, [], author="B")


def _tested(name="deterministic", check_id="repeated-runs"):
    check = {"id": check_id, "version": "1"}
    return make_claim("add", name, basis="tested", author="A", check=check)


@pytest.mark.parametrize("outcome", ["passed", "differed"])
def test_reaffirm_reruns_the_check_behind_a_tested_claim(
    edit_source, monkeypatch, outcome
):
    manifest = with_claim({}, "add", _tested())
    edit_source("functions/numeric.py")
    calls = []

    def check_seeds(names, **kwargs):
        calls.append(list(names))
        return [determinism.Result(n, outcome, runs=3, examples=2) for n in names]

    monkeypatch.setattr(determinism, "check_seeds", check_seeds)
    if outcome == "passed":
        after, _ = reaffirm(manifest, ["add"], author="B")
        assert after["add"][0].check["runs"] == 3
    else:
        with pytest.raises(ClaimError, match="differed"):
            reaffirm(manifest, ["add"], author="B")
    assert calls == [["add"]]


def test_reaffirm_refuses_a_newly_missing_package(edit_source, monkeypatch):
    manifest = with_claim({}, "add", _tested())
    edit_source("functions/numeric.py")
    monkeypatch.setattr(determinism, "missing_for", lambda name: {"numpy"})
    monkeypatch.setattr(
        determinism,
        "check_seeds",
        lambda names: [determinism.Result(n, "passed", runs=3) for n in names],
    )
    with pytest.raises(ClaimError, match="tested without numpy"):
        reaffirm(manifest, ["add"], author="B")


def test_reaffirm_refuses_a_check_it_cannot_rerun(edit_source):
    manifest = with_claim({}, "add", _tested("local-only", "no-network"))
    edit_source("functions/numeric.py")
    with pytest.raises(ClaimError, match="cannot rerun"):
        reaffirm(manifest, ["add"], author="B")


# --- Commands ---


def test_report_and_reaffirm_commands(tmp_path, capsys, edit_source):
    path = tmp_path / "manifest.json"
    manifest = with_claim({}, "add", _declared())
    write_manifest(with_claim(manifest, "sum", _declared("sum")), path)
    edit_source("functions/numeric.py")

    assert main(["claims", "report", "--manifest", str(path)]) == 0
    out = capsys.readouterr().out
    assert "STALE: code changed" in out
    assert "word_count: no claims" in out
    assert "0 current, 2 stale, 0 refused" in out

    renew = ["claims", "reaffirm", "--by", "B", "--manifest", str(path)]
    assert main([*renew, "add"]) == 0
    assert "add: renewed local-only (declared)" in capsys.readouterr().out
    assert main(["claims", "report", "--manifest", str(path)]) == 0
    assert "1 current, 1 stale, 0 refused" in capsys.readouterr().out

    # One bad name leaves the file alone, and names are required.
    before = path.read_bytes()
    assert main([*renew, "sum", "add"]) == 1
    assert "'add' has no stale claims" in capsys.readouterr().err
    assert path.read_bytes() == before
    with pytest.raises(SystemExit):
        main(renew)


@pytest.mark.parametrize("record", [False, True])
def test_check_determinism_command(tmp_path, capsys, monkeypatch, record):
    path = tmp_path / "manifest.json"
    write_manifest({}, path)
    results = [
        determinism.Result("add", "passed", runs=3, examples=2),
        determinism.Result("sum", "differed", "example 0 differs in run 2"),
    ]
    monkeypatch.setattr(determinism, "check_seeds", lambda names, runs: results)
    command = ["claims", "check-determinism", "--manifest", str(path)]
    if record:
        command += ["--record-by", "A. Person"]
    # A difference is a failure, even when others passed.
    assert main(command) == 1
    assert "sum: differed (example 0 differs in run 2)" in capsys.readouterr().out
    assert list(load_manifest(path)) == (["add"] if record else [])
