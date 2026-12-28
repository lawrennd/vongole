"""Stored L0/L1/L2 evidence artefacts (CIP-0004, CIP-0005).

CI / ``VONGOLE_REVERIFY_L1=1`` runs property examples and writes JSON.
Runtime admission loads that record by default so import does not re-fit grain.

CIP-0005 records gate ``mppca-core-properties`` as L2 on admitted Layer-2
grain components that call the MPPCA core (not on unregistered core helpers).
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from vongole.evidence.digest import implementation_digest
from vongole.registry import AdmissionError, Evidence, Spec

# 2: each component records ``implementation_sha256``.
EVIDENCE_FORMAT_VERSION = 2

# CIP-0005: L2 core-properties gate on Layer-2 admits that call mppca_fit /
# propose_split (confirm/undo are catalogue packing only — no core call).
MPPCA_CORE_L2_COMPONENTS: frozenset[str] = frozenset(
    {
        "subject_grain_seed_fit",
        "subject_grain_propose_split",
        "subject_grain_fit",
    }
)
MPPCA_CORE_PROPERTIES_GATE_ID = "mppca-core-properties"
MPPCA_CORE_PROPERTIES_GATE_VERSION = "1"
MPPCA_CORE_PROPERTIES_ARTEFACT = "tests/test_cip0005_phase1_mppca.py"


def default_evidence_path() -> Path:
    """Package-local seeds evidence artefact."""
    return Path(__file__).resolve().parent / "seeds.json"


def evidence_artefact_present(path: Path | None = None) -> bool:
    target = path or default_evidence_path()
    return target.is_file()


def _digest_value(value: Any) -> Any:
    """Reduce example values to a stable, JSON-friendly form."""
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, set):
        return sorted(_digest_value(v) for v in value)
    if isinstance(value, dict):
        return {str(k): _digest_value(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (list, tuple)):
        return [_digest_value(v) for v in value]
    if hasattr(value, "tolist") and callable(value.tolist):
        # numpy / array-like
        try:
            return _digest_value(value.tolist())
        except Exception:
            pass
    if isinstance(value, (bytes, bytearray)):
        return hashlib.sha256(bytes(value)).hexdigest()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    # Last resort: type + repr (stable enough for admission identity)
    return {"__type__": type(value).__qualname__, "__repr__": repr(value)}


def _json_default(value: Any) -> Any:
    reduced = _digest_value(value)
    if reduced is value and not isinstance(
        value, (str, int, float, bool, type(None), list, dict)
    ):
        raise TypeError(f"Object of type {type(value)!r} is not JSON serialisable")
    return reduced


def examples_digest(examples: Sequence[Mapping[str, Any]]) -> str:
    """Stable SHA-256 over example payloads (Spec inputs only are expected)."""
    normalised = [_digest_value(dict(ex)) for ex in examples]
    payload = json.dumps(normalised, sort_keys=True, default=_json_default)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def implementation_identity(implementation: Callable[..., Any]) -> dict[str, str]:
    return {
        "module": getattr(implementation, "__module__", "") or "",
        "qualname": getattr(implementation, "__qualname__", "")
        or getattr(implementation, "__name__", "")
        or "",
    }


def load_evidence_artefact(path: Path | None = None) -> dict[str, Any]:
    target = path or default_evidence_path()
    if not target.is_file():
        raise FileNotFoundError(f"Evidence artefact not found: {target}")
    data = json.loads(target.read_text(encoding="utf-8"))
    if int(data.get("format_version", 0)) != EVIDENCE_FORMAT_VERSION:
        raise AdmissionError(
            f"Unsupported evidence format_version={data.get('format_version')!r}; "
            f"expected {EVIDENCE_FORMAT_VERSION}; re-run with VONGOLE_REVERIFY_L1=1"
        )
    return data


def write_evidence_artefact(
    components: Mapping[str, Mapping[str, Any]],
    *,
    path: Path | None = None,
    recorded: date | None = None,
) -> Path:
    """Write the seeds evidence JSON (CI / reverify)."""
    target = path or default_evidence_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    when = recorded or datetime.now(timezone.utc).date()
    doc = {
        "format_version": EVIDENCE_FORMAT_VERSION,
        "recorded": when.isoformat(),
        "components": dict(components),
    }
    target.write_text(
        json.dumps(doc, indent=2, sort_keys=True, default=_json_default) + "\n",
        encoding="utf-8",
    )
    return target


def component_evidence_record(
    *,
    name: str,
    implementation: Callable[..., Any],
    spec: Spec,
    examples: Sequence[Mapping[str, Any]],
    gates: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    ident = implementation_identity(implementation)
    return {
        "name": name,
        "module": ident["module"],
        "qualname": ident["qualname"],
        "implementation_sha256": implementation_digest(implementation),
        "spec_version": spec.version,
        "examples_sha256": examples_digest(examples),
        "example_count": len(examples),
        "gates": list(gates),
    }


def mppca_core_properties_gate_record(
    *,
    recorded: date | None = None,
) -> dict[str, str]:
    """JSON gate dict for CIP-0005 L2 ``mppca-core-properties``."""
    when = recorded or datetime.now(timezone.utc).date()
    return {
        "level": "L2",
        "gate_id": MPPCA_CORE_PROPERTIES_GATE_ID,
        "gate_version": MPPCA_CORE_PROPERTIES_GATE_VERSION,
        "recorded": when.isoformat(),
        "artefact": MPPCA_CORE_PROPERTIES_ARTEFACT,
    }


def mppca_core_properties_evidence(
    *,
    recorded: date | None = None,
) -> Evidence:
    """Live Evidence object for CIP-0005 L2 ``mppca-core-properties``."""
    when = recorded or datetime.now(timezone.utc).date()
    return Evidence(
        level="L2",
        gate_id=MPPCA_CORE_PROPERTIES_GATE_ID,
        gate_version=MPPCA_CORE_PROPERTIES_GATE_VERSION,
        recorded=when,
        artefact=MPPCA_CORE_PROPERTIES_ARTEFACT,
    )


def _evidence_from_gate(
    gate: Mapping[str, Any],
    *,
    stored: Mapping[str, Any],
    default_level: str,
    default_gate_id: str,
) -> Evidence:
    recorded_raw = gate.get("recorded") or stored.get("recorded")
    if isinstance(recorded_raw, str):
        recorded = date.fromisoformat(recorded_raw[:10])
    else:
        recorded = datetime.now(timezone.utc).date()
    return Evidence(
        level=str(gate.get("level") or default_level),
        gate_id=str(gate.get("gate_id") or default_gate_id),
        gate_version=str(gate.get("gate_version") or "1"),
        recorded=recorded,
        artefact=str(
            gate.get("artefact")
            or f"stored:{stored.get('examples_sha256', '')[:12]}"
        ),
    )


def attach_stored_l1(
    name: str,
    *,
    implementation: Callable[..., Any],
    spec: Spec,
    examples: Sequence[Mapping[str, Any]],
    stored: Mapping[str, Any],
) -> Evidence:
    """Validate a stored L1 record against the live implementation + examples."""
    ident = implementation_identity(implementation)
    if stored.get("module") != ident["module"] or stored.get("qualname") != ident[
        "qualname"
    ]:
        raise AdmissionError(
            f"Stored evidence for {name!r} does not match implementation "
            f"{ident['module']}.{ident['qualname']} "
            f"(stored {stored.get('module')}.{stored.get('qualname')}); "
            "re-run with VONGOLE_REVERIFY_L1=1"
        )
    try:
        live_digest = implementation_digest(implementation)
    except AdmissionError as exc:
        raise AdmissionError(
            f"Stored evidence for {name!r} cannot be checked: {exc}"
        ) from exc
    if stored.get("implementation_sha256") != live_digest:
        raise AdmissionError(
            f"Stored evidence for {name!r} does not match the current code of "
            f"{ident['module']} or a vongole.functions module it imports; "
            "re-run with VONGOLE_REVERIFY_L1=1"
        )
    if stored.get("spec_version") != spec.version:
        raise AdmissionError(
            f"Stored evidence for {name!r} spec_version "
            f"{stored.get('spec_version')!r} != live {spec.version!r}; "
            "re-run with VONGOLE_REVERIFY_L1=1"
        )
    digest = examples_digest(examples)
    if stored.get("examples_sha256") != digest:
        raise AdmissionError(
            f"Stored evidence for {name!r} examples hash mismatch; "
            "re-run with VONGOLE_REVERIFY_L1=1"
        )
    gates = stored.get("gates") or []
    l1_gates = [g for g in gates if g.get("level") == "L1"]
    if not l1_gates:
        raise AdmissionError(f"Stored evidence for {name!r} has no L1 gate")
    return _evidence_from_gate(
        l1_gates[-1],
        stored=stored,
        default_level="L1",
        default_gate_id="property-examples",
    )


def attach_stored_higher_gates(
    name: str,
    *,
    stored: Mapping[str, Any],
) -> list[Evidence]:
    """Attach L2+ gates from a stored record; enforce CIP-0005 core L2 when required."""
    gates = stored.get("gates") or []
    higher = [g for g in gates if str(g.get("level") or "") not in {"", "L0", "L1"}]
    out = [
        _evidence_from_gate(
            g,
            stored=stored,
            default_level="L2",
            default_gate_id="stored-higher",
        )
        for g in higher
    ]
    if name in MPPCA_CORE_L2_COMPONENTS:
        has_core = any(
            e.gate_id == MPPCA_CORE_PROPERTIES_GATE_ID and e.level == "L2" for e in out
        )
        if not has_core:
            raise AdmissionError(
                f"Stored evidence for {name!r} missing L2 gate "
                f"{MPPCA_CORE_PROPERTIES_GATE_ID!r}; "
                "re-run with VONGOLE_REVERIFY_L1=1"
            )
    return out


def append_mppca_core_l2_to_collected(
    name: str,
    collected: dict[str, Any],
    *,
    recorded: date | None = None,
) -> Evidence | None:
    """During reverify, append the CIP-0005 L2 gate to a collected record."""
    if name not in MPPCA_CORE_L2_COMPONENTS:
        return None
    when = recorded or datetime.now(timezone.utc).date()
    gate = mppca_core_properties_gate_record(recorded=when)
    gates = list(collected.get("gates") or [])
    if any(
        g.get("level") == "L2" and g.get("gate_id") == MPPCA_CORE_PROPERTIES_GATE_ID
        for g in gates
    ):
        return mppca_core_properties_evidence(recorded=when)
    gates.append(gate)
    collected["gates"] = gates
    return mppca_core_properties_evidence(recorded=when)
