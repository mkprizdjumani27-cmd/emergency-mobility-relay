"""Smoke test: the package imports and exposes the agreed entrypoint."""

import inspect

from vehicle_allocation import run_allocation


def test_entrypoint_exists_with_agreed_signature():
    params = list(inspect.signature(run_allocation).parameters)
    assert params == ["scenario", "config"]
