"""Smoke tests for the vongole package (CIP-0007: registry without lynguine)."""

from __future__ import annotations

from importlib.resources import files

import pytest

from vongole import (
    __version__,
    access_namespace,
    register_component,
    set_access_namespace,
)
from vongole import registry as registry_mod


def test_version_exported():
    assert __version__


def test_type_checkers_are_told_about_annotations():
    assert files("vongole").joinpath("py.typed").is_file()


def test_register_component_exported():
    assert callable(register_component)


def test_access_namespace_seed_includes_today():
    set_access_namespace(registry_mod._DEFAULT_ACCESS_NAMESPACE)
    assert "today" in access_namespace()


def test_compute_requires_engine_or_lynguine():
    try:
        import lynguine.assess.compute  # noqa: F401
    except ImportError:
        with pytest.raises(ImportError, match="engine extra"):
            from vongole import Compute  # noqa: F401

        return

    import lynguine.assess.compute as lynguine_compute

    from vongole import Compute
    from vongole.assess.compute import Compute as AssessCompute

    assert issubclass(Compute, lynguine_compute.Compute)
    assert AssessCompute is Compute


@pytest.mark.skipif(
    __import__("importlib").util.find_spec("lynguine") is None,
    reason="lynguine not installed ([engine] extra)",
)
def test_compute_constructs_with_empty_interface():
    from vongole import Compute

    compute = Compute({})
    assert compute is not None
    assert hasattr(compute, "run")
    assert "word_count" in {
        entry["name"] for entry in compute._compute_functions_list()
    }
