"""Shared fixtures for the library tests."""

from __future__ import annotations

import pytest


@pytest.fixture
def holding(mock_modbus_unit):
    """Return the holding-register store of the mocked unit."""
    return mock_modbus_unit.holding
