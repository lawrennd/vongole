"""Typed catalogue state for grain transitions (CIP-0005 Phase 2)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class TopicCatalogue:
    """Authoritative soft-topic catalogue (keys aligned with ``R`` columns).

    ``parent`` maps each live topic key to its genealogy parent *key*
    (or ``None`` for roots). After a split, children point at
    ``SplitProposal.parent_key``, which may no longer be a live key —
    derived tree views render that as a virtual header.
    """

    keys: tuple[str, ...]
    responsibilities: np.ndarray  # (n, k)
    labels: Mapping[str, str]
    parent: Mapping[str, str | None]
    focus: str

    def __post_init__(self) -> None:
        R = np.asarray(self.responsibilities, dtype=float)
        if R.ndim != 2:
            raise ValueError(
                f"responsibilities must be 2-D, got shape {R.shape}"
            )
        if R.shape[1] != len(self.keys):
            raise ValueError(
                f"responsibilities columns {R.shape[1]} != len(keys) "
                f"{len(self.keys)}"
            )
        if self.focus not in self.keys:
            raise ValueError(
                f"focus {self.focus!r} not in keys {self.keys}"
            )
        # Frozen dataclass: assign via object.__setattr__
        object.__setattr__(self, "responsibilities", R)
        object.__setattr__(self, "labels", dict(self.labels))
        object.__setattr__(self, "parent", dict(self.parent))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, TopicCatalogue):
            return NotImplemented
        return (
            self.keys == other.keys
            and np.array_equal(self.responsibilities, other.responsibilities)
            and dict(self.labels) == dict(other.labels)
            and dict(self.parent) == dict(other.parent)
            and self.focus == other.focus
        )


@dataclass(frozen=True)
class SplitProposal:
    """Pending soft split: before/after catalogues plus genealogy tip."""

    before: TopicCatalogue
    after: TopicCatalogue
    parent_key: str
    child_keys: tuple[str, ...]

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SplitProposal):
            return NotImplemented
        return (
            self.before == other.before
            and self.after == other.after
            and self.parent_key == other.parent_key
            and self.child_keys == other.child_keys
        )
