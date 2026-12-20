"""vongole — verified assessment compute registry for the lynguine stack.

Core exports (Spec, registry, seeds) do not require lynguine (CIP-0007).
``Compute`` needs the optional ``[engine]`` extra until lynguine CIP-0021
composes the registry directly.
"""

from __future__ import annotations

from typing import Any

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

__all__ = [
    "AdmissionError",
    "Compute",
    "Evidence",
    "Property",
    "Spec",
    "access_namespace",
    "attach_implementation",
    "deferred_seed_names",
    "get_component",
    "get_registry",
    "load_seeds",
    "register_component",
    "set_access_namespace",
]
__version__ = "0.1.0a10"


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
