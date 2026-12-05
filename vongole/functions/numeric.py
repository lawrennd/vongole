"""Pure numeric assessment primitives (seed batch from referia interim helpers)."""

from __future__ import annotations

from typing import Any

import numpy as np


def _as_array(x: Any) -> np.ndarray:
    if isinstance(x, np.ndarray):
        return x
    return np.asarray(x)


def _maybe_scalar(result: Any) -> Any:
    if isinstance(result, np.generic):
        return result.item()
    if isinstance(result, np.ndarray) and result.ndim == 0:
        return result.item()
    return result


def add(a: Any, b: Any) -> Any:
    """Element-wise or scalar addition (``a + b``)."""
    return _maybe_scalar(_as_array(a) + _as_array(b))


def subtract(a: Any, b: Any) -> Any:
    """Element-wise or scalar subtraction (``a - b``)."""
    return _maybe_scalar(_as_array(a) - _as_array(b))


def multiply(a: Any, b: Any) -> Any:
    """Element-wise or scalar multiplication (``a * b``)."""
    return _maybe_scalar(_as_array(a) * _as_array(b))


def gte(value: Any, threshold: Any) -> Any:
    """Whether ``value >= threshold`` (scalar or element-wise)."""
    return _maybe_scalar(_as_array(value) >= _as_array(threshold))


def lte(value: Any, threshold: Any) -> Any:
    """Whether ``value <= threshold`` (scalar or element-wise)."""
    return _maybe_scalar(_as_array(value) <= _as_array(threshold))


def matmul(a: Any, b: Any) -> Any:
    """Matrix product (``a @ b``)."""
    return _maybe_scalar(_as_array(a) @ _as_array(b))


def dot(a: Any, b: Any) -> Any:
    """Dot product of two vectors (or last axes)."""
    return _maybe_scalar(np.dot(_as_array(a), _as_array(b)))


def max_values(values: Any) -> Any:
    """Maximum of a sequence or array."""
    return _maybe_scalar(np.max(_as_array(values)))


def len_values(values: Any) -> int:
    """Length of a sequence or array."""
    arr = _as_array(values)
    if arr.ndim == 0:
        return 1
    return int(arr.shape[0])


def sum_values(values: Any) -> Any:
    """Sum of a sequence or array."""
    return _maybe_scalar(np.sum(_as_array(values)))


def next_integer(values: Any = None, default: int = 1) -> int:
    """One more than the max of ``values``, or ``default`` when empty/None."""
    if values is None:
        return int(default)
    arr = _as_array(values)
    if arr.size == 0:
        return int(default)
    return int(np.max(arr)) + 1
