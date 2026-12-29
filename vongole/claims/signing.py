"""SSH signatures on claims manifests (CIP-000F).

A signature covers the exact bytes of a manifest file, and sits beside it as
``<manifest>.sig``. It means that the signer stands behind the whole manifest. It does not
prove that the authors and reviewers named in it made their claims.

``ssh-keygen`` does the cryptography. It exits with the same status for every failure, so
this module reads the signature and the ``allowed_signers`` file itself, to say what went
wrong. It never reads a private key or a passphrase.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from vongole.claims import (
    ClaimError,
    Manifest,
    default_manifest_path,
    parse_manifest,
    signature_path,
)

NAMESPACE = "vongole-claims"
_VERIFY_TIMEOUT = 30

_KEY_TYPES = frozenset(
    {
        "ssh-ed25519",
        "ssh-rsa",
        "ecdsa-sha2-nistp256",
        "ecdsa-sha2-nistp384",
        "ecdsa-sha2-nistp521",
        "sk-ssh-ed25519@openssh.com",
        "sk-ecdsa-sha2-nistp256@openssh.com",
    }
)
_IDENTITY = re.compile(r"[^\s,*?!\"'#]+")
_OPTION = r'[A-Za-z-]+(?:="[^"\\]*")?'
_OPTIONS = re.compile(rf"({_OPTION}(?:,{_OPTION})*)\s+(.*)")
_TIMESTAMP = re.compile(r"\d{8}(\d{4}(\d{2})?)?Z?")
_ARMOUR = re.compile(
    rb"\s*-----BEGIN SSH SIGNATURE-----\s+([A-Za-z0-9+/=\s]+)"
    rb"-----END SSH SIGNATURE-----\s*"
)


class SigningError(ClaimError):
    """Raised when a signature cannot be made or checked at all."""


def fingerprint(key: bytes) -> str:
    """The form in which ``ssh-keygen -l`` shows a public key."""
    digest = base64.b64encode(hashlib.sha256(key).digest()).decode().rstrip("=")
    return f"SHA256:{digest}"


def _read_string(data: bytes, start: int) -> tuple[bytes, int]:
    """One length-prefixed SSH string, and where the next begins."""
    begin = start + 4
    end = begin + int.from_bytes(data[start:begin], "big")
    if begin > len(data) or end > len(data):
        raise ValueError("it is cut short")
    return data[begin:end], end


# --- Allowed signers --------------------------------------------------------


@dataclass(frozen=True)
class SignerKey:
    """One line of an ``allowed_signers`` file."""

    identities: tuple[str, ...]
    options: str
    key_type: str
    key: bytes

    def line(self) -> str:
        encoded = base64.b64encode(self.key).decode()
        parts = [",".join(self.identities), self.options, self.key_type, encoded]
        return " ".join(part for part in parts if part)


@dataclass(frozen=True)
class AllowedSigners:
    """The keys an operator trusts, and whose they are."""

    keys: tuple[SignerKey, ...]

    @property
    def identities(self) -> frozenset[str]:
        return frozenset(name for key in self.keys for name in key.identities)

    def text(self) -> str:
        """What ``ssh-keygen`` is given: only what was understood here."""
        return "".join(f"{key.line()}\n" for key in self.keys)

    def digest(self) -> str:
        """SHA-256 of the entries. Comments and spacing do not matter."""
        return hashlib.sha256(self.text().encode("utf-8")).hexdigest()


def _check_options(options: str) -> None:
    seen = set()
    for option in re.findall(_OPTION, options):
        name, _, value = option.partition("=")
        name = name.lower()
        if name == "cert-authority":
            raise ClaimError("cert-authority is not supported")
        if name not in {"namespaces", "valid-after", "valid-before"}:
            raise ClaimError(f"unknown option {name!r}")
        if name in seen:
            raise ClaimError(f"option {name!r} is repeated")
        seen.add(name)
        value = value.strip('"')
        if not value:
            raise ClaimError(f"option {name!r} needs a value in double quotes")
        if name != "namespaces" and not _TIMESTAMP.fullmatch(value):
            raise ClaimError(f"{name} {value!r} is not a date such as 20270131")


def _parse_signer(line: str) -> SignerKey:
    names, _, rest = line.partition(" ")
    identities = tuple(names.split(","))
    for identity in identities:
        if not _IDENTITY.fullmatch(identity):
            raise ClaimError(
                f"{identity!r} is not a plain identity such as person@example.org. "
                "Wildcards are refused, because one key could then sign as anyone"
            )
    rest = rest.strip()
    options = ""
    if rest.split(" ", 1)[0] not in _KEY_TYPES:
        match = _OPTIONS.fullmatch(rest)
        if not match:
            raise ClaimError("expected identities, then a key type, then a key")
        options, rest = match.groups()
        _check_options(options)
    fields = rest.split()
    if len(fields) < 2 or fields[0] not in _KEY_TYPES:
        raise ClaimError("expected a known key type, then a key")
    try:
        key = base64.b64decode(fields[1], validate=True)
        inner, _ = _read_string(key, 0)
    except (binascii.Error, ValueError) as exc:
        raise ClaimError(f"the key cannot be read: {exc}") from exc
    if inner.decode("ascii", "replace") != fields[0]:
        raise ClaimError(f"the key is not of type {fields[0]}")
    return SignerKey(identities, options, fields[0], key)


def load_allowed_signers(path: str | Path) -> AllowedSigners:
    """Read an ``allowed_signers`` file. Any line not understood is refused.

    ``ssh-keygen`` passes over a malformed line without a clear message.
    """
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ClaimError(f"Cannot read allowed signers {path}: {exc}") from exc
    keys = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = " ".join(raw.split("\t")).strip()
        if not line or line.startswith("#"):
            continue
        try:
            keys.append(_parse_signer(line))
        except ClaimError as exc:
            raise ClaimError(f"Allowed signers {path}, line {number}: {exc}") from exc
    if not keys:
        raise ClaimError(f"Allowed signers {path} lists nobody")
    return AllowedSigners(tuple(keys))


# --- Checking a signature ---------------------------------------------------


@dataclass(frozen=True)
class SignatureResult:
    """What a signature shows.

    ``state`` is ``trusted``, ``unsigned``, ``unreadable``, ``namespace`` (made for
    something else), ``altered``, ``untrusted`` (good, but by nobody listed) or
    ``expired`` (outside the dates given for the key). ``signers`` holds the identities
    that the key belongs to, and is empty unless the state is ``trusted``.
    """

    state: str
    message: str
    signers: tuple[str, ...] = ()


@dataclass(frozen=True)
class ManifestFile:
    """A manifest read from a file, with the bytes that its signature covers."""

    path: Path
    claims: Manifest
    data: bytes
    signature: bytes | None = None


def read_manifest_file(path: Path | None = None) -> ManifestFile:
    """Read a manifest once, so that what is checked is what is used."""
    target = path or default_manifest_path()
    try:
        data = target.read_bytes()
    except OSError as exc:
        raise ClaimError(f"Cannot read claims manifest {target}: {exc}") from exc
    try:
        signature = signature_path(target).read_bytes()
    except FileNotFoundError:
        signature = None
    except OSError as exc:
        raise ClaimError(f"Cannot read signature of {target}: {exc}") from exc
    return ManifestFile(target, parse_manifest(data, target), data, signature)


def _parse_signature(signature: bytes) -> tuple[bytes, str]:
    """The public key and namespace inside an SSH signature."""
    match = _ARMOUR.fullmatch(signature)
    if not match:
        raise ValueError("it is not an SSH signature")
    blob = base64.b64decode(b"".join(match[1].split()), validate=True)
    if blob[:6] != b"SSHSIG" or blob[6:10] != b"\x00\x00\x00\x01":
        raise ValueError("it is not a version 1 SSH signature")
    key, position = _read_string(blob, 10)
    namespace, _ = _read_string(blob, position)
    return key, namespace.decode("utf-8")


def _ssh_keygen() -> str:
    tool = shutil.which("ssh-keygen")
    if tool is None:
        raise SigningError("ssh-keygen was not found. Install OpenSSH")
    return tool


def _run_check(arguments: list[str], data: bytes) -> tuple[bool, str]:
    try:
        done = subprocess.run(
            [_ssh_keygen(), *arguments],
            input=data,
            capture_output=True,
            timeout=_VERIFY_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SigningError(f"ssh-keygen could not run: {exc}") from exc
    return done.returncode == 0, done.stderr.decode("utf-8", "replace").strip()


def check_signature(
    data: bytes, signature: bytes | None, allowed: AllowedSigners
) -> SignatureResult:
    """Say who signed ``data``, or why the signature does not count.

    Raises :class:`SigningError` if ``ssh-keygen`` cannot give an answer.
    """
    if signature is None:
        return SignatureResult("unsigned", "it is not signed")
    try:
        key, namespace = _parse_signature(signature)
    except (binascii.Error, ValueError) as exc:
        return SignatureResult("unreadable", f"its signature cannot be read: {exc}")
    if namespace != NAMESPACE:
        return SignatureResult(
            "namespace",
            f"its signature was made for {namespace!r}, not {NAMESPACE!r}",
        )
    with tempfile.TemporaryDirectory(prefix="vongole-") as directory:
        signature_file = Path(directory, "signature")
        signature_file.write_bytes(signature)
        common = ["-n", NAMESPACE, "-s", str(signature_file)]
        good, said = _run_check(["-Y", "check-novalidate", *common], data)
        if not good:
            if "incorrect signature" in said:
                return SignatureResult("altered", "it was altered after it was signed")
            raise SigningError(f"ssh-keygen could not check a signature: {said}")

        listed = [entry for entry in allowed.keys if entry.key == key]
        if not listed:
            return SignatureResult(
                "untrusted",
                f"it was signed with key {fingerprint(key)}, which is not listed in "
                "the allowed signers",
            )
        allowed_file = Path(directory, "allowed_signers")
        allowed_file.write_text(allowed.text(), encoding="utf-8")
        signers, refusals = [], []
        for identity in sorted({name for entry in listed for name in entry.identities}):
            good, said = _run_check(
                ["-Y", "verify", "-f", str(allowed_file), "-I", identity, *common],
                data,
            )
            if good:
                signers.append(identity)
            else:
                refusals.append(said.replace(f"{allowed_file}:", "line "))
    if signers:
        return SignatureResult(
            "trusted", f"it was signed by {' and '.join(signers)}", tuple(signers)
        )
    detail = " ".join(refusals[0].split())
    if "expired" in detail or "not yet valid" in detail:
        return SignatureResult(
            "expired", f"its signer's key is not valid today: {detail}"
        )
    return SignatureResult("untrusted", f"its signer's key is not accepted: {detail}")


# --- Making a signature -----------------------------------------------------


def sign_manifest(key: Path, manifest: ManifestFile) -> str:
    """Sign the manifest that was read, with an SSH key, and return the key's fingerprint.

    ``key`` is a private key file, or a public key whose private half is in
    ``ssh-agent``. ``ssh-keygen`` asks for any passphrase itself. The new signature
    replaces an old one only after it has been checked against the file.
    """
    target = manifest.path
    # Through standard input and output, because given a file name ssh-keygen may keep
    # an existing signature and still report success.
    try:
        done = subprocess.run(
            [_ssh_keygen(), "-Y", "sign", "-f", str(key), "-n", NAMESPACE],
            input=manifest.data,
            stdout=subprocess.PIPE,
            check=False,
        )
    except OSError as exc:
        raise SigningError(f"ssh-keygen could not run: {exc}") from exc
    if done.returncode != 0:
        raise SigningError(f"ssh-keygen could not sign with {key}")
    try:
        blob, _ = _parse_signature(done.stdout)
        key_type = _read_string(blob, 0)[0].decode("ascii")
    except (binascii.Error, ValueError) as exc:
        raise SigningError(f"ssh-keygen gave an unusable signature: {exc}") from exc
    probe = AllowedSigners((SignerKey(("signer",), "", key_type, blob),))
    result = check_signature(target.read_bytes(), done.stdout, probe)
    if result.state != "trusted":
        raise SigningError(f"The new signature was not kept: {result.message}")

    handle, temporary = tempfile.mkstemp(dir=target.parent, prefix=".signature-")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(done.stdout)
        os.chmod(temporary, 0o644)
        os.replace(temporary, signature_path(target))
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return fingerprint(blob)
