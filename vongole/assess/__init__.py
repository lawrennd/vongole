"""Assessment-layer surfaces for vongole.

``Compute`` requires the ``[engine]`` extra (lynguine) until CIP-0021
composition lands in lynguine.
"""

from __future__ import annotations

from typing import Any

__all__ = ["Compute"]


def __getattr__(name: str) -> Any:
    if name == "Compute":
        from vongole.assess.compute import Compute as _Compute

        return _Compute
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
