"""Smoke tests for the vongole package skeleton."""

import lynguine.assess.compute

from vongole import Compute
from vongole.assess.compute import Compute as AssessCompute


def test_version_exported():
    import vongole

    assert vongole.__version__


def test_compute_subclasses_lynguine():
    assert issubclass(Compute, lynguine.assess.compute.Compute)
    assert AssessCompute is Compute


def test_compute_constructs_with_empty_interface():
    compute = Compute({})
    assert compute is not None
    assert hasattr(compute, "run")
