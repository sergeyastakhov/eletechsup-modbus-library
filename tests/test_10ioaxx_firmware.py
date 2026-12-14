"""The two 10IOAXX firmwares: detection by response time and the delay in milliseconds."""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING

import pytest

from eletechsup_modbus_library import (
    EletechsupDevice,
    ValueNotStoredError,
    ValueOutOfRangeError,
    require_profile,
)
from eletechsup_modbus_library.families.family_10ioaxx import IOAXXSettingsBlock

if TYPE_CHECKING:
    from modbus_connection.mock import MockModbusUnit

RETURN_TIME = 0x00FC

FAST_DELAY = 0.001
SLOW_DELAY = 0.120


def make_device(unit: MockModbusUnit) -> EletechsupDevice:
    """Bind a 10IOA04 to the unit."""
    return EletechsupDevice(unit, require_profile("10IOA04"))


def timed(unit: MockModbusUnit, delays: list[float]) -> MockModbusUnit:
    """Delay every holding read; the list is consumed per read, the last value repeats."""
    original = unit.read_holding_registers
    pending = list(delays)

    async def read(address: int, count: int) -> list[int]:
        delay = pending.pop(0) if len(pending) > 1 else pending[0]
        await asyncio.sleep(delay)
        return await original(address, count)

    unit.read_holding_registers = read  # type: ignore[method-assign]
    return unit


def paced(unit: MockModbusUnit, response: float) -> MockModbusUnit:
    """Delay reads by ``response`` and emulate the transport's message spacing."""
    original = unit.read_holding_registers
    last_finished = 0.0

    async def read(address: int, count: int) -> list[int]:
        nonlocal last_finished
        spacing = unit.message_spacing
        wait = spacing - (time.monotonic() - last_finished)
        if wait > 0:
            await asyncio.sleep(wait)
        await asyncio.sleep(response)
        try:
            return await original(address, count)
        finally:
            last_finished = time.monotonic()

    unit.read_holding_registers = read  # type: ignore[method-assign]
    return unit


@pytest.fixture
def writes(mock_modbus_unit):
    """Collect every write the code under test performs."""
    events = []
    mock_modbus_unit.on_write(events.append)
    return events


async def test_the_firmware_is_unknown_before_the_first_poll(mock_modbus_unit) -> None:
    """Nothing is timed until the settings block is used."""
    settings = make_device(mock_modbus_unit).settings

    assert isinstance(settings, IOAXXSettingsBlock)
    assert settings.firmware is None


async def test_a_fast_module_is_detected_by_its_response_time(mock_modbus_unit) -> None:
    """A product read in about a millisecond means the fast firmware."""
    timed(mock_modbus_unit, [FAST_DELAY])
    settings = make_device(mock_modbus_unit).settings

    await settings.async_update()

    assert settings.firmware == "fast"
    assert settings.return_time_step_ms == 1
    assert settings.max_return_time_steps == 1000
    assert settings.max_return_time_ms == 1000


async def test_a_slow_module_is_detected_by_its_response_time(mock_modbus_unit) -> None:
    """A product read in tens of milliseconds means the slow firmware."""
    timed(mock_modbus_unit, [SLOW_DELAY])
    settings = make_device(mock_modbus_unit).settings

    await settings.async_update()

    assert settings.firmware == "slow"
    assert settings.return_time_step_ms == 40
    assert settings.max_return_time_steps == 25
    assert settings.max_return_time_ms == 1000


async def test_the_transport_overhead_does_not_hide_the_fast_firmware(mock_modbus_unit) -> None:
    """Through the HA transport a fast module answers in about 46 ms, still below the threshold."""
    timed(mock_modbus_unit, [0.046])
    settings = make_device(mock_modbus_unit).settings

    await settings.async_update()

    assert settings.firmware == "fast"


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        pytest.param(0.020, "fast", id="fast"),
        pytest.param(0.120, "slow", id="slow"),
    ],
)
async def test_the_configured_spacing_does_not_hide_the_firmware(
    mock_modbus_unit, response: float, expected: str
) -> None:
    """The transport's own pause must not land inside the measured response time."""
    paced(mock_modbus_unit, response)
    device = EletechsupDevice(mock_modbus_unit, require_profile("10IOA04"), message_spacing_ms=100)

    await device.settings.async_update()

    assert device.settings.firmware == expected
    assert mock_modbus_unit.message_spacing == 0.1


async def test_one_slow_read_does_not_change_the_variant(mock_modbus_unit) -> None:
    """The median of three reads ignores a single slow answer."""
    timed(mock_modbus_unit, [FAST_DELAY, FAST_DELAY, SLOW_DELAY])
    settings = make_device(mock_modbus_unit).settings

    await settings.async_detect_firmware()

    assert settings.firmware == "fast"


async def test_the_detection_writes_nothing(mock_modbus_unit, writes) -> None:
    """The variant is measured, not written: no frame may change the device."""
    timed(mock_modbus_unit, [FAST_DELAY])
    settings = make_device(mock_modbus_unit).settings

    await settings.async_detect_firmware()

    assert writes == []


async def test_the_delay_is_read_in_milliseconds(mock_modbus_unit) -> None:
    """The raw step count is multiplied by the step of the detected firmware."""
    mock_modbus_unit.holding[RETURN_TIME] = 10
    timed(mock_modbus_unit, [FAST_DELAY])
    fast = make_device(mock_modbus_unit).settings
    await fast.async_update()
    assert fast.return_time_ms == 10

    mock_modbus_unit.holding[RETURN_TIME] = 10
    timed(mock_modbus_unit, [SLOW_DELAY])
    slow = make_device(mock_modbus_unit).settings
    await slow.async_update()
    assert slow.return_time_ms == 400


async def test_the_delay_is_written_on_the_fast_firmware(mock_modbus_unit) -> None:
    """50 ms is 50 steps on the fast firmware."""
    timed(mock_modbus_unit, [FAST_DELAY])
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()

    applied = await settings.set_return_time(50)

    assert mock_modbus_unit.holding[RETURN_TIME] == 50
    assert applied == 50


async def test_the_delay_is_rounded_on_the_slow_firmware(mock_modbus_unit) -> None:
    """100 ms becomes two steps of 40 ms, and the method reports 80 ms."""
    timed(mock_modbus_unit, [SLOW_DELAY])
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()

    applied = await settings.set_return_time(100)

    assert mock_modbus_unit.holding[RETURN_TIME] == 2
    assert applied == 80


async def test_the_slow_firmware_accepts_its_full_limit(mock_modbus_unit) -> None:
    """1000 ms is 25 steps on the slow firmware and 1000 on the fast one."""
    timed(mock_modbus_unit, [SLOW_DELAY])
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()

    applied = await settings.set_return_time(1000)

    assert mock_modbus_unit.holding[RETURN_TIME] == 25
    assert applied == 1000


async def test_a_delay_above_the_limit_is_refused(mock_modbus_unit, writes) -> None:
    """1040 ms is refused before a frame."""
    timed(mock_modbus_unit, [FAST_DELAY])
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()
    writes.clear()

    with pytest.raises(ValueOutOfRangeError):
        await settings.set_return_time(1040)

    assert writes == []


async def test_a_step_that_was_not_stored_is_reported(mock_modbus_unit) -> None:
    """The verification compares the step count, not the milliseconds."""
    timed(mock_modbus_unit, [FAST_DELAY])
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()
    original = mock_modbus_unit.write_register

    async def store_another(address: int, value: int) -> None:
        await original(address, value + 1)

    mock_modbus_unit.write_register = store_another  # type: ignore[method-assign]

    with pytest.raises(ValueNotStoredError):
        await settings.set_return_time(50)
