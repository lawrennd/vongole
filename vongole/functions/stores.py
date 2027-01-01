"""Named-store status introspection (CIP-0002 Wave 1).

Display-only free function. Uses lynguine ``store_stat`` when available;
falls back to local ``os.stat`` otherwise.
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from typing import Any

__all__ = ["named_store_status", "size_human"]

_STORE_HINTS = ("filename", "type", "directory")


def size_human(n: int | float | None) -> str:
    """Human-readable byte count (KiB / MiB / GiB)."""
    value = float(n or 0)
    if value < 1024:
        return f"{int(value)} B"
    for unit in ("KiB", "MiB", "GiB"):
        value /= 1024.0
        if value < 1024:
            return f"{value:.1f} {unit}"
    value /= 1024.0
    return f"{value:.1f} TiB"


def _store_get(value: Any, key: str, default: Any = None) -> Any:
    getter = getattr(value, "get", None)
    if callable(getter):
        return getter(key, default)
    if isinstance(value, Mapping):
        return value.get(key, default)
    return default


def _with_abs_directory(details: Any, base_directory: Any) -> Any:
    directory = _store_get(details, "directory")
    if not base_directory or not directory or os.path.isabs(str(directory)):
        return details
    abs_dir = os.path.abspath(os.path.join(str(base_directory), str(directory)))
    if isinstance(details, dict):
        out = dict(details)
        out["directory"] = abs_dir
        return out
    return details


def _store_stat(details: Mapping, base_directory: Any = None) -> dict[str, Any]:
    details = _with_abs_directory(details, base_directory)
    try:
        from lynguine.access.io import store_stat
    except ImportError:
        store_stat = None
    if store_stat is not None:
        try:
            return dict(store_stat(details))
        except Exception:
            try:
                return dict(store_stat(dict(details)))
            except Exception:
                pass
    filename = str(_store_get(details, "filename") or "")
    directory = str(_store_get(details, "directory") or ".")
    path = filename if os.path.isabs(filename) else os.path.join(directory, filename)
    abs_path = os.path.abspath(path)
    codec = _store_get(details, "compress")
    if not codec and filename.endswith(".gz"):
        codec = "gzip"
    if not os.path.exists(abs_path):
        return {
            "path": abs_path,
            "exists": False,
            "mtime": None,
            "size_bytes": 0,
            "codec": codec,
            "logical_type": _store_get(details, "type"),
            "role": _store_get(details, "role"),
        }
    st = os.stat(abs_path)
    import datetime as _dt

    mtime = _dt.datetime.fromtimestamp(
        st.st_mtime, tz=_dt.datetime.now().astimezone().tzinfo
    )
    return {
        "path": abs_path,
        "exists": True,
        "mtime": mtime.isoformat(),
        "size_bytes": st.st_size,
        "codec": codec,
        "logical_type": _store_get(details, "type"),
        "role": _store_get(details, "role"),
    }


def _is_store(value: Any) -> bool:
    return any(
        _store_get(value, key) not in (None, "") for key in _STORE_HINTS
    )


def _iter_interface_items(interface: Any) -> Iterator[tuple[Any, Any]]:
    items = getattr(interface, "items", None)
    if callable(items):
        try:
            yield from items()
            return
        except TypeError:
            pass
    if isinstance(interface, Mapping):
        yield from interface.items()


def _frame_catalogue(frame: Any) -> dict[str, Any]:
    if frame is None:
        return {}
    columns_attr = getattr(frame, "columns", None)
    columns = [str(c) for c in list(columns_attr)] if columns_attr is not None else []
    index = getattr(getattr(frame, "index", None), "name", None)
    try:
        n_rows = int(len(frame))
    except TypeError:
        n_rows = None
    out: dict[str, Any] = {}
    if n_rows is not None:
        out["n_rows"] = n_rows
    if columns:
        out["columns"] = columns
    if index:
        out["index"] = str(index)
    return out


def named_store_status(
    interface: Mapping | None = None,
    data: Any = None,
    llm_cache_dir: str | None = None,
    **_kwargs: object,
) -> dict[str, Any]:
    """Mapping of named Access stores → file facts + catalogue.

    Does not dump cell values (payloads, embeddings, unit text).
    """
    status: dict[str, Any] = {}
    base = None
    if interface is not None:
        base = _store_get(interface, "base_directory") or getattr(
            interface, "directory", None
        )
    if interface:
        for key, details in _iter_interface_items(interface):
            if not _is_store(details):
                continue
            entry = _store_stat(details, base_directory=base)
            entry["size_human"] = size_human(entry.get("size_bytes"))
            declared = _store_get(details, "columns")
            if declared:
                entry.setdefault("columns", [str(c) for c in list(declared)])
            index = _store_get(details, "index")
            if index:
                entry.setdefault("index", str(index))
            entry.setdefault("role", key)
            if key in {"input", "output", "cache", "data"}:
                if _store_get(details, "select") is not None:
                    entry.setdefault("n_rows", 1)
                elif isinstance(_store_get(details, "explode"), Mapping):
                    pass
                else:
                    cat = _frame_catalogue(data)
                    if "n_rows" in cat:
                        entry.setdefault("n_rows", cat["n_rows"])
                    if cat.get("columns") and "columns" not in entry:
                        entry["columns"] = cat["columns"]
                    if cat.get("index") and "index" not in entry:
                        entry["index"] = cat["index"]
            status[str(key)] = entry
    if llm_cache_dir:
        exists = os.path.isdir(llm_cache_dir)
        status["llm_diskcache"] = {
            "label": "API cost cache; not analysis state",
            "path": os.path.abspath(llm_cache_dir),
            "exists": exists,
            "size_bytes": 0,
            "size_human": "—",
        }
    return status
