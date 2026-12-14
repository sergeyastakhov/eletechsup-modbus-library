"""The inter-frame pause of a device, forwarded to the Modbus unit."""

from __future__ import annotations

import pytest

from eletechsup_modbus_library import (
    MAX_MESSAGE_SPACING_MS,
    EletechsupDevice,
    require_profile,
)

PROFILE = require_profile("10IOA04")


@pytest.fixture
def spacing_calls(mock_modbus_unit):
    """Record every call the device makes to the unit's spacing setter."""
    calls: list[float] = []
    original = mock_modbus_unit.set_message_spacing

    def record(seconds: float) -> None:
        calls.append(seconds)
        original(seconds)

    mock_modbus_unit.set_message_spacing = record  # type: ignore[method-assign]
    return calls


def test_without_a_pause_the_unit_is_not_touched(mock_modbus_unit, spacing_calls) -> None:
    """A device created without a spacing leaves the transport setting alone."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE)

    assert device.message_spacing_ms is None
    assert spacing_calls == []


def test_the_pause_is_forwarded_in_seconds(mock_modbus_unit, spacing_calls) -> None:
    """100 ms becomes set_message_spacing(0.1)."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE, message_spacing_ms=100)

    assert device.message_spacing_ms == 100
    assert spacing_calls == [0.1]
    assert mock_modbus_unit.message_spacing == 0.1


def test_zero_removes_the_pause(mock_modbus_unit, spacing_calls) -> None:
    """An explicit zero clears the per-unit spacing at the transport."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE, message_spacing_ms=100)
    spacing_calls.clear()

    device.set_message_spacing(0)

    assert device.message_spacing_ms == 0
    assert spacing_calls == [0]
    assert mock_modbus_unit.message_spacing == 0


def test_the_pause_changes_at_runtime(mock_modbus_unit, spacing_calls) -> None:
    """The setter applies the new value without recreating the device."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE)

    device.set_message_spacing(50)

    assert device.message_spacing_ms == 50
    assert spacing_calls == [0.05]
    assert mock_modbus_unit.message_spacing == 0.05


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(-1, id="negative"),
        pytest.param(MAX_MESSAGE_SPACING_MS + 1, id="above-the-limit"),
        pytest.param(True, id="bool"),
        pytest.param(1.5, id="float"),
        pytest.param("100", id="string"),
    ],
)
def test_an_invalid_pause_is_rejected(mock_modbus_unit, spacing_calls, value) -> None:
    """A bad value is refused before the transport is touched."""
    with pytest.raises(ValueError, match="message spacing"):
        EletechsupDevice(mock_modbus_unit, PROFILE, message_spacing_ms=value)

    assert spacing_calls == []
    assert mock_modbus_unit.message_spacing == 0.0


def test_a_bad_runtime_change_keeps_the_old_value(mock_modbus_unit, spacing_calls) -> None:
    """A rejected change does not overwrite the value already applied."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE, message_spacing_ms=100)
    spacing_calls.clear()

    with pytest.raises(ValueError, match="message spacing"):
        device.set_message_spacing(-5)

    assert device.message_spacing_ms == 100
    assert spacing_calls == []
    assert mock_modbus_unit.message_spacing == 0.1
