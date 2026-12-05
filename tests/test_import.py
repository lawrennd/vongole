"""Smoke tests for the vongole package."""

import lynguine.assess.compute

from vongole import Compute, register_component, __version__
from vongole.assess.compute import Compute as AssessCompute


def test_version_exported():
    assert __version__


def test_compute_subclasses_lynguine():
    assert issubclass(Compute, lynguine.assess.compute.Compute)
    assert AssessCompute is Compute


def test_compute_constructs_with_empty_interface():
    compute = Compute({})
    assert compute is not None
    assert hasattr(compute, "run")
    assert "word_count" in {
        entry["name"] for entry in compute._compute_functions_list()
    }


def test_register_component_exported():
    assert callable(register_component)
