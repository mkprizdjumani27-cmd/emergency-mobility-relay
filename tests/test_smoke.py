"""Chunk 0 smoke test: the package imports and exposes the agreed entrypoint.

Updated in Chunk 4 (user ruling 2026-11-28): ``run_allocation`` now takes the
loaded ``Scenario`` object — its ``graph`` is the *raw* graph and closures are
stripped internally (KNOWN_ISSUES #12) — and the Ch0 stub is retired.
"""

import inspect

import pytest

from vehicle_allocation import run_allocation


def test_entrypoint_exists_with_agreed_signature():
    params = list(inspect.signature(run_allocation).parameters)
    assert params == ["scenario", "config"]


def test_entrypoint_is_no_longer_a_stub():
    with pytest.raises(AttributeError):
        run_allocation(None)  # None has no .graph — proves the body runs
