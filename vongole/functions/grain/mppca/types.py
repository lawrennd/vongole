"""Typed MPPCA fit records (CIP-0005 Phase 1)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True)
class PPCAComponent:
    """One weighted PPCA component (subset of fit_weighted_ppca output)."""

    mu: np.ndarray
    U_q: np.ndarray
    lambdas: np.ndarray
    log_det: float = 0.0
    weight_sum: float = 0.0
    q: int = 0
    extras: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> PPCAComponent:
        known = {"mu", "U_q", "lambdas_q", "lambdas", "log_det", "weight_sum", "q"}
        lambdas = d.get("lambdas_q", d.get("lambdas"))
        extras = {k: v for k, v in d.items() if k not in known}
        return cls(
            mu=np.asarray(d["mu"]),
            U_q=np.asarray(d["U_q"]),
            lambdas=np.asarray(lambdas),
            log_det=float(d.get("log_det", 0.0)),
            weight_sum=float(d.get("weight_sum", 0.0)),
            q=int(d.get("q", 0)),
            extras=extras,
        )

    def to_dict(self) -> dict[str, Any]:
        out = {
            "mu": self.mu,
            "U_q": self.U_q,
            "lambdas_q": self.lambdas,
            "log_det": self.log_det,
            "weight_sum": self.weight_sum,
            "q": self.q,
        }
        out.update(self.extras)
        return out


@dataclass(frozen=True)
class MPPCAFit:
    """Mixture-of-PPCA fit; ``to_dict()`` preserves the pre-Phase-1 key set."""

    responsibilities: np.ndarray
    means: np.ndarray
    pi: np.ndarray
    sigma2: float
    components: tuple[PPCAComponent, ...]
    n_iter: int
    seed: int
    collapsed: bool
    k: int | None = None
    # Optional EM joint-LL trace (not part of the legacy dict surface).
    ll_history: tuple[float, ...] = ()

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> MPPCAFit:
        cfs = d.get("component_fits") or []
        components = tuple(PPCAComponent.from_dict(cf) for cf in cfs)
        R = np.asarray(d["responsibilities"])
        k = d.get("k", R.shape[1] if R.ndim == 2 else None)
        ll_hist = d.get("ll_history", ())
        if ll_hist is None:
            ll_hist = ()
        return cls(
            responsibilities=R,
            means=np.asarray(d["means"]),
            pi=np.asarray(d["pi"]),
            sigma2=float(d["sigma2"]),
            components=components,
            n_iter=int(d.get("n_iter", 0)),
            seed=int(d.get("seed", 0)),
            collapsed=bool(d.get("collapsed", False)),
            k=int(k) if k is not None else None,
            ll_history=tuple(float(x) for x in ll_hist),
        )

    def to_dict(self) -> dict[str, Any]:
        """Legacy dict shape used by goldens and catalogue callers.

        ``ll_history`` is intentionally omitted so Phase 1 remains
        behaviour-preserving against pre-split ``main``.
        """
        R = self.responsibilities
        k = self.k if self.k is not None else int(R.shape[1])
        return {
            "responsibilities": self.responsibilities,
            "means": self.means,
            "pi": self.pi,
            "sigma2": float(self.sigma2),
            "n_iter": int(self.n_iter),
            "component_fits": [c.to_dict() for c in self.components],
            "seed": int(self.seed),
            "k": int(k),
            "collapsed": bool(self.collapsed),
        }

    # Dict-compatible access for in-package call sites during Phase 1.
    def __getitem__(self, key: str) -> Any:
        return self.to_dict()[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.to_dict().get(key, default)


def as_fit_dict(fit: MPPCAFit | Mapping[str, Any]) -> dict[str, Any]:
    """Normalise MPPCAFit or dict to the legacy dict shape."""
    if isinstance(fit, MPPCAFit):
        return fit.to_dict()
    return dict(fit)
