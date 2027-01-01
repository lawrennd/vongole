"""Visualization helpers (CIP-0003 Wave C; ``vongole[viz]`` preferred)."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any


def histogram(
    x: Sequence[Any],
    filename: str,
    directory: str = ".",
    **kwargs: Any,
) -> str:
    """Write a histogram artefact under ``directory``; return its path.

    With matplotlib (``vongole[viz]``), writes an image. Without it, writes a
    JSON counts sidecar so admission/L1 stay dependency-light.
    """
    out_dir = Path(directory)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / filename
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        counts = Counter(list(x))
        sidecar = path.with_suffix(path.suffix + ".json")
        sidecar.write_text(json.dumps({"counts": dict(counts)}), encoding="utf-8")
        return str(sidecar)

    fig, ax = plt.subplots()
    ax.hist(list(x), **kwargs)
    fig.savefig(path)
    plt.close(fig)
    return str(path)
