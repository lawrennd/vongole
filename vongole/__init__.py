"""vongole — verified assessment compute registry for the lynguine stack.

Core exports (Spec, registry, seeds) do not require lynguine (CIP-0007).
``Compute`` needs the optional ``[engine]`` extra until lynguine CIP-0021
composes the registry directly.
"""

from __future__ import annotations

from typing import Any

from vongole.candidates import (
    PROFILE_DEVELOPMENT,
    CandidateEntry,
    candidate,
    clear_candidates,
    format_candidates_report,
    get_candidates,
    list_candidates,
    load_candidate_paths,
)
from vongole.registry import (
    AdmissionError,
    Evidence,
    Property,
    Spec,
    access_namespace,
    attach_implementation,
    get_component,
    get_registry,
    register_component,
    set_access_namespace,
)
from vongole.seeds import deferred_seed_names, load_seeds
from vongole.usage import LLMUsage, collect_llm_usage, record_llm_usage

__all__ = [
    "AdmissionError",
    "CandidateEntry",
    "Compute",
    "Evidence",
    "LLMUsage",
    "PROFILE_DEVELOPMENT",
    "Property",
    "Spec",
    "access_namespace",
    "attach_implementation",
    "candidate",
    "clear_candidates",
    "collect_llm_usage",
    "deferred_seed_names",
    "format_candidates_report",
    "get_candidates",
    "get_component",
    "get_registry",
    "list_candidates",
    "load_candidate_paths",
    "load_seeds",
    "record_llm_usage",
    "register_component",
    "set_access_namespace",
]
__version__ = "0.1.0a13"


def __getattr__(name: str) -> Any:
    if name == "Compute":
        try:
            from vongole.assess.compute import Compute as _Compute
        except ImportError as exc:
            raise ImportError(
                "vongole.Compute requires the engine extra "
                "(pip install 'vongole[engine]' or 'lynguine[assess]'). "
                "Registry APIs import without lynguine."
            ) from exc
        return _Compute
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
