"""CIP-000F: policies, and checking components against them."""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from vongole import candidates
from vongole.__main__ import main
from vongole.claims import (
    ClaimError,
    default_manifest_path,
    make_claim,
    policy_check,
    with_claim,
    write_manifest,
)
from vongole.claims.policy import (
    Policy,
    PolicyError,
    Requirement,
    load_policy,
    parse_policy,
)
from vongole.claims.policy_check import (
    PolicyRefusal,
    check_components,
    require_components,
)
from vongole.registry import clear_registry, get_registry
from vongole.seeds import load_seeds

NO_AI = "no-generative-ai"
LOCAL = "local-only"
HEAD = 'name = "exams"\nversion = "1"\nmode = "enforce"\n'
GOOD = HEAD + f'[require.{NO_AI}]\nbasis = ["reviewed"]\n'


@pytest.fixture(scope="module", autouse=True)
def _seeds():
    clear_registry()
    load_seeds()
    yield
    clear_registry()


def _policy(*requirements, mode="enforce"):
    return Policy("exams", "1", mode, requirements)


def _declared(component="add", name=LOCAL):
    return make_claim(component, name, basis="declared", author="A. Person")


def _reviewed(component="add", name=LOCAL, reviewer="B. Person"):
    return make_claim(
        component,
        name,
        basis="reviewed",
        author="A. Person",
        reviewer=reviewer,
        note="Read the code.",
    )


def _tested(component="add", name=LOCAL):
    check = {"id": "some-check", "version": "1"}
    return make_claim(component, name, basis="tested", author="A. Person", check=check)


def _check(claim, requirement, component="add"):
    manifest = with_claim({}, component, claim)
    [result] = check_components([component], _policy(requirement), [manifest])
    return result


def _kinds(result):
    return [failure.kind for failure in result.failures]


# --- Policy file ---


def test_a_policy_is_read(tmp_path):
    path = tmp_path / "policy.toml"
    path.write_text(
        HEAD
        + f'[require.{NO_AI}]\nbasis = ["reviewed", "tested"]\n'
        + "independent_review = true\nmax_age_days = 30\nmatch_packages = true\n"
        + '[require."example.org/approved-for-exams"]\nbasis = ["declared"]\n'
    )
    assert load_policy(path) == Policy(
        "exams",
        "1",
        "enforce",
        (
            Requirement(NO_AI, ("reviewed", "tested"), True, 30, True),
            Requirement("example.org/approved-for-exams", ("declared",)),
        ),
    )


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("name = ", "not valid TOML"),
        (GOOD + 'basis = ["tested"]\n', "not valid TOML"),
        ("colour = 1\n" + GOOD, r"unknown settings \['colour'\]"),
        (GOOD + "max_age = 3\n", r"no-generative-ai.*unknown settings \['max_age'\]"),
        (HEAD, r"missing settings \['require'\]"),
        (HEAD + "[require]\n", "at least one claim"),
        (HEAD + "require = 1\n", "must be a table"),
        (HEAD + "[require]\nlocal-only = 1\n", "expected a table"),
        (GOOD.replace('"1"', "1"), "version must be text in quotes"),
        (GOOD.replace('"exams"', '" "'), "name must be text"),
        (GOOD.replace('"enforce"', '"warn"'), "unknown mode 'warn'"),
        (GOOD.replace('"enforce"', '["enforce"]'), "unknown mode"),
        (GOOD.replace("generative", "genertive"), "unknown claim 'no-genertive-ai'"),
        (GOOD.replace('["reviewed"]', "[]"), "at least one basis"),
        (GOOD.replace('["reviewed"]', '"reviewed"'), "basis must be a list"),
        (GOOD.replace('"reviewed"', '"guessed"'), "unknown basis 'guessed'"),
        (GOOD.replace('"reviewed"', "[1]"), "unknown basis"),
        (GOOD.replace('"reviewed"', '"enforced"'), "reserved"),
        (GOOD.replace('"reviewed"', '"reviewed", "reviewed"'), "repeated"),
        (HEAD + f"[require.{NO_AI}]\n", "basis must be a list"),
        (GOOD + "max_age_days = 0\n", "max_age_days"),
        (GOOD + "max_age_days = true\n", "max_age_days"),
        (GOOD + "max_age_days = 1.5\n", "max_age_days"),
        (GOOD + "independent_review = 1\n", "independent_review must be true or false"),
        (GOOD + 'match_packages = "no"\n', "match_packages must be true or false"),
        (GOOD + 'signers = ["a@example.org"]\n', "needs allowed_signers"),
        ('allowed_signers = "missing"\n' + GOOD, "Cannot read allowed signers"),
        ("allowed_signers = 1\n" + GOOD, "must be a file name"),
        (GOOD + "signers = []\n", "at least one name"),
        (GOOD + 'signers = "a"\n', "at least one name"),
        (GOOD + "signers = [1]\n", "list of names"),
        (GOOD + '[[admit_from]]\npackage = "x"\n', "not supported yet"),
        (HEAD + "[require.example.org/x]\n", "needs quotes"),
        (HEAD + '[require.example.org]\nbasis = ["reviewed"]\n', "needs quotes"),
    ],
)
def test_a_policy_with_a_mistake_is_refused(text, message):
    with pytest.raises(PolicyError, match=message):
        parse_policy(text)


@pytest.mark.parametrize("basis", [("tested",), ("reviewed", "declared")])
def test_independent_review_must_have_an_effect(basis):
    with pytest.raises(PolicyError, match="has no effect"):
        Requirement(LOCAL, basis, independent_review=True)


def test_a_claim_cannot_be_required_twice():
    with pytest.raises(PolicyError, match="more than once"):
        _policy(Requirement(LOCAL, ("tested",)), Requirement(LOCAL, ("declared",)))


@pytest.mark.parametrize("content", [None, b"\xff\xfe"])
def test_an_unreadable_policy_is_named(tmp_path, content):
    path = tmp_path / "policy.toml"
    if content is not None:
        path.write_bytes(content)
    with pytest.raises(PolicyError, match="policy.toml"):
        load_policy(path)


def test_the_digest_covers_settings_and_not_layout():
    base = parse_policy(GOOD).digest()
    assert parse_policy("# a comment\n" + GOOD.replace(" = ", "=")).digest() == base
    for changed in (
        GOOD.replace("enforce", "report"),
        GOOD.replace('"1"', '"2"'),
        GOOD.replace('"reviewed"', '"tested"'),
        GOOD + "max_age_days = 9\n",
        GOOD + "match_packages = true\n",
        GOOD + "independent_review = true\n",
    ):
        assert parse_policy(changed).digest() != base


# --- Checking components ---


def test_a_suitable_claim_passes_and_is_named():
    claim = _declared()
    result = _check(claim, Requirement(LOCAL, ("declared",)))
    assert result.passed
    assert result.relied_on == (claim,)


def test_every_name_gets_a_result_in_order():
    names = ["word_count", "nope", "add", "nope"]
    policy = _policy(Requirement(LOCAL, ("declared",)))
    manifest = {name: (_declared(name),) for name in ("word_count", "add")}
    results = check_components(names, policy, [manifest])
    assert [result.component for result in results] == names
    assert [result.passed for result in results] == [True, False, True, False]


def test_vongoles_own_manifest_is_the_default():
    policy = _policy(Requirement(LOCAL, ("declared",)))
    assert check_components(["add"], policy)[0].passed


def test_every_requirement_must_be_met():
    manifest = with_claim({}, "add", _declared())
    policy = _policy(
        Requirement(LOCAL, ("declared",)), Requirement(NO_AI, ("declared",))
    )
    [result] = check_components(["add"], policy, [manifest])
    assert not result.passed
    assert [(f.kind, f.claim) for f in result.failures] == [("no-claim", NO_AI)]


@pytest.mark.parametrize("field", ["implementation_sha256", "spec_sha256"])
def test_a_stale_claim_fails(field):
    claim = replace(_reviewed(), **{field: "0" * 64})
    result = _check(claim, Requirement(LOCAL, ("reviewed",)))
    assert _kinds(result) == ["stale"]
    assert "reaffirm add --by PERSON --reviewer PERSON" in result.failures[0].message


def test_a_claim_refused_by_the_import_check_fails():
    claim = replace(_reviewed("llm_chat", NO_AI), basis="declared", reviewer=None)
    result = _check(claim, Requirement(NO_AI, ("declared",)), "llm_chat")
    assert _kinds(result) == ["refused"]


def test_a_basis_that_is_not_accepted_fails():
    result = _check(_declared(), Requirement(LOCAL, ("reviewed", "tested")))
    assert _kinds(result) == ["basis"]
    assert "reviewed or tested" in result.failures[0].message


def test_one_suitable_claim_is_enough():
    manifest = with_claim(with_claim({}, "add", _declared()), "add", _tested())
    policy = _policy(Requirement(LOCAL, ("tested",)))
    [result] = check_components(["add"], policy, [manifest])
    assert result.passed
    assert [claim.basis for claim in result.relied_on] == ["tested"]


@pytest.mark.parametrize("reviewer", ["A. Person", " a.  PERSON "])
def test_independent_review_needs_two_people(reviewer):
    claim = _reviewed(reviewer=reviewer)
    assert _check(claim, Requirement(LOCAL, ("reviewed",))).passed
    strict = Requirement(LOCAL, ("reviewed", "tested"), independent_review=True)
    assert _kinds(_check(claim, strict)) == ["not-independent"]
    assert _check(_reviewed(), strict).passed
    assert _check(_tested(), strict).passed


@pytest.mark.parametrize(
    ("days_ago", "kinds"), [(0, []), (30, []), (31, ["too-old"]), (-1, ["future"])]
)
def test_max_age(days_ago, kinds):
    made = datetime.now(UTC).date() - timedelta(days=days_ago)
    claim = replace(_declared(), date=made.isoformat())
    limited = Requirement(LOCAL, ("declared",), max_age_days=30)
    assert _kinds(_check(claim, limited)) == kinds
    assert _check(claim, Requirement(LOCAL, ("declared",))).passed


def test_match_packages():
    strict = Requirement(LOCAL, ("declared",), match_packages=True)
    claim = _declared()
    assert _check(claim, strict).passed

    other = replace(claim, packages={**claim.packages, "python": "3.0.0"})
    result = _check(other, strict)
    assert _kinds(result) == ["packages"]
    assert "python 3.0.0 then" in result.failures[0].message
    assert _check(other, Requirement(LOCAL, ("declared",))).passed
    assert _kinds(_check(replace(claim, packages={}), strict)) == ["packages"]


def test_a_vongole_release_does_not_change_the_packages():
    claim = _declared()
    claim = replace(claim, packages={**claim.packages, "vongole": "0.0.1"})
    strict = Requirement(LOCAL, ("declared",), match_packages=True)
    assert _check(claim, strict).passed


def test_a_candidate_never_passes(monkeypatch):
    # Even one with the name of an admitted component that has good claims.
    monkeypatch.setitem(candidates._CANDIDATES, "add", object())
    result = _check(_declared(), Requirement(LOCAL, ("declared",)))
    assert _kinds(result) == ["candidate"]


@pytest.mark.parametrize(
    ("name", "kind"), [("render_liquid", "lynguine"), ("nope", "unknown")]
)
def test_names_that_are_not_components_fail(name, kind):
    policy = _policy(Requirement(LOCAL, ("declared",)))
    # A claim about such a name changes nothing.
    [result] = check_components([name], policy, [{name: (_declared(),)}])
    assert _kinds(result) == [kind]


@pytest.mark.parametrize(
    ("names", "message"), [([], "no component names"), ("add", "not one string")]
)
def test_names_must_be_a_list_with_something_in_it(names, message):
    policy = _policy(Requirement(LOCAL, ("declared",)))
    with pytest.raises(ClaimError, match=message):
        check_components(names, policy)


def test_claims_can_come_from_several_manifests():
    policy = _policy(
        Requirement(LOCAL, ("declared",)), Requirement(NO_AI, ("declared",))
    )
    first = with_claim({}, "add", _declared())
    second = with_claim({}, "add", _declared(name=NO_AI))
    assert not check_components(["add"], policy, [first])[0].passed
    assert check_components(["add"], policy, [first, second])[0].passed
    # A stale claim in one does not spoil a good one in another.
    stale = {"add": (replace(_declared(), spec_sha256="0" * 64),)}
    assert check_components(["add"], policy, [stale, first, second])[0].passed


def test_enforce_raises_every_failure_and_report_does_not():
    requirement = Requirement(LOCAL, ("declared",))
    names = ["add", "llm_chat", "nope"]
    with pytest.raises(PolicyRefusal) as caught:
        require_components(names, _policy(requirement))
    message = str(caught.value)
    assert "'llm_chat' does not meet policy 'exams': no 'local-only' claim" in message
    assert "'nope' does not meet" in message
    assert "'add'" not in message
    assert [result.passed for result in caught.value.results] == [True, False, False]

    results = require_components(names, _policy(requirement, mode="report"))
    assert [result.passed for result in results] == [True, False, False]
    assert require_components(["add"], _policy(requirement))[0].passed


# --- Command ---


@pytest.fixture
def policy_file(tmp_path):
    path = tmp_path / "policy.toml"
    path.write_text(HEAD + f'[require.{LOCAL}]\nbasis = ["declared"]\n')
    return path


def _run(policy_file, *args):
    return main(["policy", "check", "--policy", str(policy_file), *args])


def test_command_reports_each_name(policy_file, capsys):
    assert _run(policy_file, "add", "llm_chat") == 1
    out = capsys.readouterr().out
    assert "add: passes (local-only declared by " in out
    assert "llm_chat: FAILS - no 'local-only' claim" in out
    assert "1 pass, 1 fail" in out
    assert "Signatures were not checked" in out
    assert _run(policy_file, "add") == 0


def test_command_in_report_mode_exits_0(policy_file, capsys):
    policy_file.write_text(policy_file.read_text().replace("enforce", "report"))
    assert _run(policy_file, "llm_chat") == 0
    assert "FAILS" in capsys.readouterr().out


def test_command_can_check_everything(policy_file, capsys):
    assert _run(policy_file, "--all", "--json") == 1
    out = json.loads(capsys.readouterr().out)
    assert [c["name"] for c in out["components"]] == sorted(get_registry())
    assert out["claims_signed"] is False
    assert out["passed"] is False
    assert out["policy"]["sha256"] == load_policy(policy_file).digest()
    by_name = {component["name"]: component for component in out["components"]}
    assert by_name["add"]["claims"][0]["name"] == LOCAL
    assert by_name["llm_chat"]["failures"][0]["kind"] == "no-claim"


def test_command_uses_the_manifests_named(policy_file, tmp_path, capsys):
    mine = tmp_path / "mine.json"
    write_manifest(with_claim({}, "llm_chat", _declared("llm_chat")), mine)
    assert _run(policy_file, "llm_chat", "--manifest", str(mine)) == 0
    # Naming a manifest replaces vongole's own, unless that is named too.
    assert _run(policy_file, "add", "--manifest", str(mine)) == 1
    both = ["--manifest", str(mine), "--manifest", "vongole"]
    assert _run(policy_file, "add", "llm_chat", *both) == 0


def test_command_exits_2_when_it_cannot_check(policy_file, tmp_path, capsys):
    broken = tmp_path / "broken.json"
    shutil.copy(default_manifest_path(), broken)
    broken.write_text(broken.read_text()[:-20])
    good_then_broken = ["--manifest", "vongole", "--manifest", str(broken)]
    assert _run(policy_file, "add", *good_then_broken) == 2
    assert "broken.json" in capsys.readouterr().err
    assert _run(tmp_path / "missing.toml", "add") == 2
    assert _run(policy_file) == 2
    assert _run(policy_file, "add", "--all") == 2


def test_nothing_uses_a_policy_unless_asked():
    # Phase 3 adds no hook to loading or running a component.
    users = [
        path.name
        for path in default_manifest_path().parents[1].rglob("*.py")
        if "policy_check" in path.read_text(encoding="utf-8")
        and path.name != "policy_check.py"
    ]
    assert users == ["__main__.py"]
    assert policy_check.__doc__ and "Nothing here runs when a pipeline does" in (
        policy_check.__doc__
    )
