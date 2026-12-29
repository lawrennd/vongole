"""CIP-000F: signed manifests, and policies that name the signers they trust."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from vongole.__main__ import main
from vongole.claims import (
    ClaimError,
    default_manifest_path,
    load_manifest,
    make_claim,
    signature_path,
    with_claim,
    write_manifest,
)
from vongole.claims import signing
from vongole.claims.policy import PolicyError, load_policy
from vongole.claims.policy_check import check_components, require_components
from vongole.claims.signing import (
    SigningError,
    check_signature,
    load_allowed_signers,
    read_manifest_file,
    sign_manifest,
)
from vongole.registry import clear_registry
from vongole.seeds import load_seeds

NO_AI = "no-generative-ai"
LOCAL = "local-only"
ANA = "ana@example.org"
BEN = "ben@example.org"


@pytest.fixture(scope="module", autouse=True)
def _seeds():
    clear_registry()
    load_seeds()
    yield
    clear_registry()


@pytest.fixture(scope="module")
def keys(tmp_path_factory):
    """Throwaway keys. Nobody's own keys or agent are used."""
    folder = tmp_path_factory.mktemp("keys")
    for name, passphrase in (("ana", ""), ("ben", ""), ("locked", "secret")):
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", passphrase]
            + ["-C", "test", "-f", str(folder / name)],
            check=True,
        )
    return folder


def _public(keys, name):
    return " ".join((keys / f"{name}.pub").read_text().split()[:2])


@pytest.fixture
def signers(keys, tmp_path):
    path = tmp_path / "allowed_signers"
    path.write_text(
        f"# people we trust\n{ANA} {_public(keys, 'ana')} a comment\n\n"
        f"{BEN}\t{_public(keys, 'ben')}\n"
    )
    return path


def _claims(*names):
    manifest = {}
    for name in names:
        claim = make_claim("add", name, basis="declared", author="A. Person")
        manifest = with_claim(manifest, "add", claim)
    return manifest


@pytest.fixture
def manifest(tmp_path):
    return write_manifest(_claims(LOCAL, NO_AI), tmp_path / "claims.json")


def _sign(keys, name, path):
    return sign_manifest(keys / name, read_manifest_file(path))


def _state(path, allowed):
    stored = read_manifest_file(path)
    return check_signature(stored.data, stored.signature, load_allowed_signers(allowed))


# --- Checking a signature ---


def test_a_signature_is_trusted_and_names_the_signer(keys, signers, manifest):
    shown = _sign(keys, "ana", manifest)
    result = _state(manifest, signers)
    assert (result.state, result.signers) == ("trusted", (ANA,))
    listed = subprocess.run(
        ["ssh-keygen", "-l", "-f", str(keys / "ana.pub")],
        capture_output=True,
        text=True,
        check=True,
    )
    assert shown in listed.stdout


def test_a_signature_can_be_checked_by_hand(keys, signers, manifest):
    _sign(keys, "ana", manifest)
    done = subprocess.run(
        ["ssh-keygen", "-Y", "verify", "-f", str(signers), "-I", ANA]
        + ["-n", "vongole-claims", "-s", str(signature_path(manifest))],
        input=manifest.read_bytes(),
        capture_output=True,
        check=False,
    )
    assert done.returncode == 0


def test_an_unsigned_manifest(signers, manifest):
    assert _state(manifest, signers).state == "unsigned"


def test_an_altered_manifest(keys, signers, manifest):
    _sign(keys, "ana", manifest)
    manifest.write_bytes(manifest.read_bytes().replace(b"A. Person", b"B. Person"))
    assert _state(manifest, signers).state == "altered"


def test_even_a_change_of_layout_counts_as_altered(keys, signers, manifest):
    _sign(keys, "ana", manifest)
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    assert _state(manifest, signers).state == "altered"


def test_a_signer_who_is_not_listed_is_untrusted(keys, signers, manifest):
    fingerprint = _sign(keys, "ben", manifest)
    signers.write_text(f"{ANA} {_public(keys, 'ana')}\n")
    result = _state(manifest, signers)
    assert result.state == "untrusted"
    assert fingerprint in result.message


def test_a_signature_made_for_something_else(keys, signers, manifest):
    done = subprocess.run(
        ["ssh-keygen", "-Y", "sign", "-f", str(keys / "ana"), "-n", "git"],
        input=manifest.read_bytes(),
        capture_output=True,
        check=True,
    )
    signature_path(manifest).write_bytes(done.stdout)
    result = _state(manifest, signers)
    assert result.state == "namespace"
    assert "'git'" in result.message


@pytest.mark.parametrize(
    ("option", "state"),
    [
        ('valid-before="20200101"', "expired"),
        ('valid-after="29990101Z"', "expired"),
        ('namespaces="git"', "untrusted"),
        ('valid-after="20200101",namespaces="git,vongole-*"', "trusted"),
    ],
)
def test_limits_on_a_key_apply(keys, signers, manifest, option, state):
    _sign(keys, "ana", manifest)
    signers.write_text(f"{ANA} {option} {_public(keys, 'ana')}\n")
    assert _state(manifest, signers).state == state


@pytest.mark.parametrize("change", ["empty", "text", "short", "version"])
def test_an_unreadable_signature(keys, signers, manifest, change):
    _sign(keys, "ana", manifest)
    path = signature_path(manifest)
    good = path.read_text()
    lines = good.splitlines()
    path.write_text(
        {
            "empty": "",
            "text": "signed by ana",
            "short": "\n".join([lines[0], lines[1][:40], lines[-1]]),
            "version": good.replace("U1NIU0lHAAAAAQ", "U1NIU0lHAAAAAg"),
        }[change]
    )
    assert path.read_text() != good
    assert _state(manifest, signers).state == "unreadable"


def test_without_ssh_keygen_nothing_is_decided(keys, signers, manifest, monkeypatch):
    _sign(keys, "ana", manifest)
    monkeypatch.setattr(signing.shutil, "which", lambda name: None)
    with pytest.raises(SigningError, match="not found"):
        _state(manifest, signers)


def test_an_answer_that_is_not_understood_is_not_a_verdict(
    keys, signers, manifest, monkeypatch
):
    # Such as an ssh-keygen too old to know about signatures.
    _sign(keys, "ana", manifest)
    monkeypatch.setattr(signing, "_run_check", lambda *_: (False, "unknown option"))
    with pytest.raises(SigningError, match="unknown option"):
        _state(manifest, signers)


def test_a_bad_signature_does_not_stop_the_manifest_loading(manifest):
    signature_path(manifest).write_text("nonsense")
    assert load_manifest(manifest)
    assert read_manifest_file(manifest).claims == load_manifest(manifest)


# --- Allowed signers ---


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("* KEY", "Wildcards are refused"),
        ("*@example.org KEY", "Wildcards are refused"),
        ("ana@example.org,!ben@example.org KEY", "not a plain identity"),
        ("ana@example.org cert-authority KEY", "cert-authority is not supported"),
        ('ana@example.org colour="red" KEY', "unknown option 'colour'"),
        ('ana@example.org valid-before="soon" KEY', "not a date"),
        ("ana@example.org valid-before KEY", "needs a value"),
        ('ana@example.org namespaces="a",namespaces="b" KEY', "repeated"),
        ("ana@example.org", "expected identities"),
        ("KEY", "known key type|expected identities"),
        ("ana@example.org ssh-ed25519", "expected a known key type"),
        ("ana@example.org ssh-ed25519 !!!", "key cannot be read"),
        ("ana@example.org ssh-ed25519 AAAA", "key cannot be read"),
        ("ana@example.org ssh-rsa BLOB", "not of type ssh-rsa"),
        ("garbage line", "expected identities"),
    ],
)
def test_a_line_that_is_not_understood_is_refused(keys, tmp_path, line, message):
    key = _public(keys, "ana")
    path = tmp_path / "signers"
    line = line.replace("KEY", key).replace("BLOB", key.split()[1])
    path.write_text(f"# first\n{line}\n")
    with pytest.raises(ClaimError, match=f"line 2: .*({message})"):
        load_allowed_signers(path)


@pytest.mark.parametrize("text", ["", "# nobody\n\n"])
def test_a_list_of_nobody_is_refused(tmp_path, text):
    path = tmp_path / "signers"
    path.write_text(text)
    with pytest.raises(ClaimError, match="lists nobody"):
        load_allowed_signers(path)


# --- Signing ---


def test_signing_again_replaces_the_signature(keys, signers, manifest):
    # Given a file name, ssh-keygen would keep the first and report success.
    _sign(keys, "ana", manifest)
    _sign(keys, "ben", manifest)
    assert _state(manifest, signers).signers == (BEN,)


def test_a_failed_signing_keeps_the_old_signature(keys, manifest, tmp_path):
    _sign(keys, "ana", manifest)
    before = signature_path(manifest).read_bytes()
    with pytest.raises(SigningError, match="could not sign"):
        sign_manifest(tmp_path / "no-such-key", read_manifest_file(manifest))
    assert signature_path(manifest).read_bytes() == before


def test_a_file_that_changes_during_signing_is_not_signed(keys, manifest):
    read = read_manifest_file(manifest)
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    with pytest.raises(SigningError, match="altered"):
        sign_manifest(keys / "ana", read)
    assert not signature_path(manifest).exists()
    assert not list(manifest.parent.glob(".signature-*"))


def test_changing_the_claims_removes_the_signature(keys, manifest):
    _sign(keys, "ana", manifest)
    write_manifest(load_manifest(manifest), manifest)
    assert signature_path(manifest).exists()
    write_manifest(_claims(LOCAL), manifest)
    assert not signature_path(manifest).exists()


# --- Policies ---


def _policy(tmp_path, signers, trusted, mode="enforce"):
    """``trusted`` maps each required claim to its signers."""
    text = f'name = "exams"\nversion = "1"\nmode = "{mode}"\n'
    text += f'allowed_signers = "{signers.name}"\n'
    for claim, names in trusted.items():
        text += f'[require.{claim}]\nbasis = ["declared"]\nsigners = {names}\n'
    path = tmp_path / "policy.toml"
    path.write_text(text)
    return path


def _check(policy, *paths):
    files = [read_manifest_file(path) for path in paths]
    [result] = check_components(["add"], load_policy(policy), files)
    return result


def test_a_claim_counts_if_a_trusted_person_signed_it(
    keys, signers, manifest, tmp_path
):
    policy = _policy(tmp_path, signers, {LOCAL: [ANA]})
    result = _check(policy, manifest)
    assert [failure.kind for failure in result.failures] == ["unsigned"]
    _sign(keys, "ana", manifest)
    result = _check(policy, manifest)
    assert result.passed
    assert result.signed_by == {LOCAL: (ANA,)}


def test_trust_is_separate_for_each_claim(keys, signers, manifest, tmp_path):
    policy = _policy(tmp_path, signers, {LOCAL: [ANA], NO_AI: [BEN]})
    _sign(keys, "ana", manifest)
    result = _check(policy, manifest)
    assert [(f.kind, f.claim) for f in result.failures] == [("signer", NO_AI)]

    # Ben signs a manifest of his own, and both are used.
    other = write_manifest(_claims(NO_AI), tmp_path / "other.json")
    _sign(keys, "ben", other)
    result = _check(policy, manifest, other)
    assert result.passed
    assert result.signed_by == {LOCAL: (ANA,), NO_AI: (BEN,)}


def test_altered_and_untrusted_are_told_apart(keys, signers, manifest, tmp_path):
    policy = _policy(tmp_path, signers, {LOCAL: [ANA]})
    signers.write_text(f"{ANA} {_public(keys, 'ana')}\n")
    _sign(keys, "ben", manifest)
    assert [f.kind for f in _check(policy, manifest).failures] == ["untrusted"]
    _sign(keys, "ana", manifest)
    manifest.write_bytes(manifest.read_bytes() + b" ")
    assert [f.kind for f in _check(policy, manifest).failures] == ["altered"]


def test_a_signature_does_not_excuse_a_poor_claim(keys, signers, manifest, tmp_path):
    _sign(keys, "ana", manifest)
    policy = _policy(tmp_path, signers, {LOCAL: [ANA]})
    policy.write_text(policy.read_text().replace("declared", "reviewed"))
    assert [f.kind for f in _check(policy, manifest).failures] == ["basis"]


def test_a_plain_mapping_is_unsigned(signers, tmp_path):
    policy = load_policy(_policy(tmp_path, signers, {LOCAL: [ANA]}))
    [result] = check_components(["add"], policy, [_claims(LOCAL)])
    assert [failure.kind for failure in result.failures] == ["unsigned"]


def test_report_mode_still_raises_if_signatures_cannot_be_checked(
    keys, signers, manifest, tmp_path, monkeypatch
):
    _sign(keys, "ana", manifest)
    policy = load_policy(_policy(tmp_path, signers, {LOCAL: [ANA]}, mode="report"))
    monkeypatch.setattr(signing.shutil, "which", lambda name: None)
    with pytest.raises(SigningError):
        require_components(["add"], policy, [read_manifest_file(manifest)])


def test_a_policy_cannot_be_half_signed(signers, tmp_path):
    path = _policy(tmp_path, signers, {LOCAL: [ANA], NO_AI: [ANA]})
    whole = path.read_text()
    path.write_text(whole[: whole.rindex("signers")])
    with pytest.raises(PolicyError, match="no-generative-ai.*signers is missing"):
        load_policy(path)
    path.write_text(whole.replace(ANA, "nobody@example.org"))
    with pytest.raises(PolicyError, match="not in allowed_signers"):
        load_policy(path)
    path.write_text(whole.replace(f"['{ANA}']", f"['{ANA}', '{ANA}']"))
    with pytest.raises(PolicyError, match="repeated"):
        load_policy(path)


def test_the_policy_digest_covers_the_keys_trusted(keys, signers, tmp_path):
    path = _policy(tmp_path, signers, {LOCAL: [ANA]})
    before = load_policy(path).digest()
    signers.write_text("# another comment\n" + signers.read_text())
    assert load_policy(path).digest() == before
    signers.write_text(f"{ANA} {_public(keys, 'ben')}\n")
    changed_key = load_policy(path).digest()
    assert changed_key != before
    signers.write_text(f"{ANA},{BEN} {_public(keys, 'ben')}\n")
    path.write_text(path.read_text().replace(f"'{ANA}'", f"'{BEN}'"))
    assert load_policy(path).digest() not in {before, changed_key}


# --- Commands ---


def test_sign_and_verify_commands(keys, signers, manifest, capsys):
    place = ["--manifest", str(manifest)]
    verify = ["claims", "verify", "--allowed-signers", str(signers), *place]
    assert main([*verify, "--signer", ANA]) == 1
    assert "not signed" in capsys.readouterr().out

    assert main(["claims", "sign", "--key", str(keys / "ana"), *place]) == 0
    out = capsys.readouterr().out
    assert "2 claims: 2 current, 0 stale, 0 refused" in out
    assert "SHA256:" in out

    assert main([*verify, "--signer", ANA]) == 0
    assert f"signed by {ANA}" in capsys.readouterr().out
    assert main([*verify, "--signer", BEN]) == 1
    assert f"not signed by {BEN}" in capsys.readouterr().out
    assert main([*verify, "--signer", "nobody@example.org"]) == 2
    signers.write_text("nonsense\n")
    assert main([*verify, "--signer", ANA]) == 2


def test_sign_refuses_claims_that_are_not_current(keys, manifest, capsys):
    data = json.loads(manifest.read_text())
    data["components"]["add"][0]["spec_sha256"] = "0" * 64
    manifest.write_text(json.dumps(data))
    sign = ["claims", "sign", "--key", str(keys / "ana"), "--manifest", str(manifest)]
    assert main(sign) == 1
    assert "1 stale" in capsys.readouterr().out
    write_manifest({}, manifest)
    assert main(sign) == 1
    assert "no claims to sign" in capsys.readouterr().err
    assert not signature_path(manifest).exists()


def test_a_command_that_changes_claims_says_the_signature_went(keys, manifest, capsys):
    data = json.loads(manifest.read_text())
    data["components"]["add"][0]["spec_sha256"] = "0" * 64
    manifest.write_text(json.dumps(data))
    _sign(keys, "ana", manifest)
    place = ["--manifest", str(manifest)]
    assert main(["claims", "reaffirm", "add", "--by", "B", *place]) == 0
    assert "signature was removed" in capsys.readouterr().out
    assert not signature_path(manifest).exists()


def test_policy_command_shows_who_signed(keys, signers, manifest, tmp_path, capsys):
    _sign(keys, "ana", manifest)
    policy = _policy(tmp_path, signers, {LOCAL: [ANA]})
    check = ["policy", "check", "--policy", str(policy), "--manifest", str(manifest)]
    assert main([*check, "add"]) == 0
    out = capsys.readouterr().out
    assert f"signed by {ANA}" in out
    assert "Only claims signed by someone the policy trusts" in out
    assert main([*check, "add", "--json"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["claims_signed"] is True
    assert shown["components"][0]["signed_by"] == {LOCAL: [ANA]}


def test_policy_command_exits_2_if_signatures_cannot_be_checked(
    keys, signers, manifest, tmp_path, monkeypatch, capsys
):
    _sign(keys, "ana", manifest)
    policy = _policy(tmp_path, signers, {LOCAL: [ANA]}, mode="report")
    monkeypatch.setattr(signing.shutil, "which", lambda name: None)
    check = ["policy", "check", "--policy", str(policy), "--manifest", str(manifest)]
    assert main([*check, "add"]) == 2


def test_a_locked_key_is_never_unlocked_by_vongole(keys, manifest, monkeypatch):
    # ssh-keygen asks for the passphrase itself. Here nobody answers.
    seen = {}
    real = subprocess.run

    def run(command, **options):
        seen.update(options)
        return real(
            command,
            **options,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env={"PATH": str(Path(shutil.which("ssh-keygen") or "").parent)},
        )

    monkeypatch.setattr(
        signing,
        "subprocess",
        SimpleNamespace(
            run=run,
            PIPE=subprocess.PIPE,
            TimeoutExpired=subprocess.TimeoutExpired,
        ),
    )
    with pytest.raises(SigningError, match="could not sign"):
        _sign(keys, "locked", manifest)
    assert seen["input"] == manifest.read_bytes()
    assert not signature_path(manifest).exists()


def test_the_packaged_signature_matches_if_there_is_one():
    stored = read_manifest_file(default_manifest_path())
    if stored.signature is None:
        return
    key, namespace = signing._parse_signature(stored.signature)
    kind = signing._read_string(key, 0)[0].decode()
    probe = signing.AllowedSigners((signing.SignerKey(("x",), "", kind, key),))
    assert namespace == signing.NAMESPACE
    assert check_signature(stored.data, stored.signature, probe).state == "trusted"
