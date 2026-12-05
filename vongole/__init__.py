"""vongole — verified assessment compute registry for the lynguine stack."""

from vongole.assess.compute import Compute
from vongole.registry import (
    AdmissionError,
    Evidence,
    Property,
    Spec,
    attach_implementation,
    get_component,
    get_registry,
    register_component,
)
from vongole.seeds import deferred_seed_names, load_seeds

__all__ = [
    "AdmissionError",
    "Compute",
    "Evidence",
    "Property",
    "Spec",
    "attach_implementation",
    "deferred_seed_names",
    "get_component",
    "get_registry",
    "load_seeds",
    "register_component",
]
__version__ = "0.1.0a2"
