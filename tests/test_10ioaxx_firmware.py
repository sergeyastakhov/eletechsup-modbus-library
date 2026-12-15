"""The two 10IOAXX firmwares: detection by the delay register and the delay in milliseconds."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from modbus_connection import ModbusProtocolError, ModbusTimeoutError

from eletechsup_modbus_library import (
    EletechsupDevice,
    ValueNotStoredError,
    ValueOutOfRangeError,
    require_profile,
)
from eletechsup_modbus_library.families.family_10ioaxx import IOAXXSettingsBlock
from eletechsup_modbus_library.families.family_10ioaxx.const import FIRMWARE_PROBE_RETURN_TIME

if TYPE_CHECKING:
    from modbus_connection.mock import MockModbusUnit

RETURN_TIME = 0x00FC
PROBE = FIRMWARE_PROBE_RETURN_TIME


def make_device(unit: MockModbusUnit, *, message_spacing_ms: int | None = None) -> EletechsupDevice:
    """Bind a 10IOA04 to the unit."""
    return EletechsupDevice(unit, require_profile("10IOA04"), message_spacing_ms=message_spacing_ms)


def slow_on_probe(unit: MockModbusUnit) -> MockModbusUnit:
    """Make writing 26 clear the delay register, as the slow firmware does."""
    original = unit.write_register

    async def write(address: int, value: int) -> None:
        await original(address, value)
        if address == RETURN_TIME and value == PROBE:
            unit.holding[RETURN_TIME] = 0
            raise ModbusProtocolError("Expected response to match request")

    unit.write_register = write  # type: ignore[method-assign]
    return unit


def delayed_reads(unit: MockModbusUnit, delay: float) -> MockModbusUnit:
    """Delay every holding read, as a slow master or a proxy would."""
    original = unit.read_holding_registers

    async def read(address: int, count: int) -> list[int]:
        await asyncio.sleep(delay)
        return await original(address, count)

    unit.read_holding_registers = read  # type: ignore[method-assign]
    return unit


@pytest.fixture
def writes(mock_modbus_unit):
    """Collect every write the code under test performs."""
    events = []
    mock_modbus_unit.on_write(events.append)
    return events


async def test_the_firmware_is_unknown_before_the_first_poll(mock_modbus_unit) -> None:
    """Nothing is probed until the settings block is used."""
    settings = make_device(mock_modbus_unit).settings

    assert isinstance(settings, IOAXXSettingsBlock)
    assert settings.firmware is None


async def test_a_fast_module_is_detected_by_the_delay_register(mock_modbus_unit) -> None:
    """Writing 26 stays 26 on the fast firmware and the original value is restored."""
    mock_modbus_unit.holding[RETURN_TIME] = 0
    settings = make_device(mock_modbus_unit).settings

    await settings.async_update()

    assert settings.firmware == "fast"
    assert settings.return_time_step_ms == 1
    assert settings.max_return_time_steps == 1000
    assert settings.max_return_time_ms == 1000
    assert mock_modbus_unit.holding[RETURN_TIME] == 0


async def test_a_fast_module_with_a_value_above_25_needs_no_write(mock_modbus_unit, writes) -> None:
    """A value above the slow limit is already the fast firmware."""
    mock_modbus_unit.holding[RETURN_TIME] = 100
    settings = make_device(mock_modbus_unit).settings

    await settings.async_detect_firmware()

    assert settings.firmware == "fast"
    assert mock_modbus_unit.holding[RETURN_TIME] == 100
    assert writes == []


async def test_a_slow_module_is_detected_by_the_probe(mock_modbus_unit) -> None:
    """Writing 26 clears the delay register to 0 on the slow firmware."""
    mock_modbus_unit.holding[RETURN_TIME] = 10
    slow_on_probe(mock_modbus_unit)
    settings = make_device(mock_modbus_unit).settings

    await settings.async_update()

    assert settings.firmware == "slow"
    assert settings.return_time_step_ms == 40
    assert settings.max_return_time_steps == 25
    assert settings.max_return_time_ms == 1000
    assert mock_modbus_unit.holding[RETURN_TIME] == 10


async def test_the_probe_writes_only_26_and_the_original_value(mock_modbus_unit, writes) -> None:
    """The fast probe writes 26 and restores the original value, nothing else."""
    mock_modbus_unit.holding[RETURN_TIME] = 5
    settings = make_device(mock_modbus_unit).settings

    await settings.async_detect_firmware()

    assert [(event.address, event.values) for event in writes] == [
        (RETURN_TIME, [PROBE]),
        (RETURN_TIME, [5]),
    ]


async def test_a_probe_value_other_than_26_or_0_is_an_error(mock_modbus_unit, writes) -> None:
    """An unexpected answer is reported and the original value is restored first."""
    mock_modbus_unit.holding[RETURN_TIME] = 10
    original = mock_modbus_unit.write_register

    async def write(address: int, value: int) -> None:
        await original(address, value)
        if address == RETURN_TIME and value == PROBE:
            mock_modbus_unit.holding[RETURN_TIME] = 7

    mock_modbus_unit.write_register = write  # type: ignore[method-assign]
    settings = make_device(mock_modbus_unit).settings

    with pytest.raises(ValueNotStoredError):
        await settings.async_detect_firmware()

    assert mock_modbus_unit.holding[RETURN_TIME] == 10
    assert [(event.address, event.values) for event in writes] == [
        (RETURN_TIME, [PROBE]),
        (RETURN_TIME, [10]),
    ]


async def test_a_failed_restore_is_reported(mock_modbus_unit) -> None:
    """A device that keeps another value after the probe raises instead of hiding it."""
    mock_modbus_unit.holding[RETURN_TIME] = 10
    original = mock_modbus_unit.write_register

    async def write(address: int, value: int) -> None:
        await original(address, value)
        if address == RETURN_TIME and value in (PROBE, 10):
            mock_modbus_unit.holding[RETURN_TIME] = 0

    mock_modbus_unit.write_register = write  # type: ignore[method-assign]
    settings = make_device(mock_modbus_unit).settings

    with pytest.raises(ValueNotStoredError):
        await settings.async_detect_firmware()


async def test_a_failed_first_read_writes_nothing(mock_modbus_unit, writes) -> None:
    """When the original value cannot be read, no probe write is made."""
    mock_modbus_unit.fail_read(RETURN_TIME, ModbusTimeoutError())
    settings = make_device(mock_modbus_unit).settings

    with pytest.raises(ModbusTimeoutError):
        await settings.async_detect_firmware()

    assert writes == []
    assert mock_modbus_unit.holding.get(RETURN_TIME) is None


async def test_a_write_timeout_still_restores_the_original_value(mock_modbus_unit, writes) -> None:
    """A transport error while probing does not leave the device at the probe value."""
    mock_modbus_unit.holding[RETURN_TIME] = 10
    original = mock_modbus_unit.write_register

    async def write(address: int, value: int) -> None:
        if address == RETURN_TIME and value == PROBE:
            raise ModbusTimeoutError("probe write timed out")
        await original(address, value)

    mock_modbus_unit.write_register = write  # type: ignore[method-assign]
    settings = make_device(mock_modbus_unit).settings

    with pytest.raises(ModbusTimeoutError):
        await settings.async_detect_firmware()

    assert mock_modbus_unit.holding[RETURN_TIME] == 10
    assert [(event.address, event.values) for event in writes] == [(RETURN_TIME, [10])]


@pytest.mark.parametrize(
    ("slow", "expected"),
    [
        pytest.param(False, "fast", id="fast"),
        pytest.param(True, "slow", id="slow"),
    ],
)
async def test_the_configured_spacing_does_not_change_the_result(
    mock_modbus_unit, writes, slow: bool, expected: str
) -> None:
    """The pause between frames is not part of the detection."""
    mock_modbus_unit.holding[RETURN_TIME] = 10
    if slow:
        slow_on_probe(mock_modbus_unit)
    device = make_device(mock_modbus_unit, message_spacing_ms=100)

    await device.settings.async_update()

    assert device.settings.firmware == expected
    assert mock_modbus_unit.message_spacing == 0.1


async def test_a_slow_transport_does_not_change_the_result(mock_modbus_unit) -> None:
    """A slow master or proxy cannot make the fast firmware look slow."""
    mock_modbus_unit.holding[RETURN_TIME] = 10
    delayed_reads(mock_modbus_unit, 0.1)

    settings = make_device(mock_modbus_unit).settings
    await settings.async_detect_firmware()

    assert settings.firmware == "fast"


async def test_the_delay_is_read_in_milliseconds(mock_modbus_unit) -> None:
    """The raw step count is multiplied by the step of the detected firmware."""
    mock_modbus_unit.holding[RETURN_TIME] = 10
    fast = make_device(mock_modbus_unit).settings
    await fast.async_update()
    assert fast.firmware == "fast"
    assert fast.return_time_ms == 10

    slow_on_probe(mock_modbus_unit)
    slow = make_device(mock_modbus_unit).settings
    await slow.async_update()
    assert slow.firmware == "slow"
    assert slow.return_time_ms == 400


async def test_the_delay_is_written_on_the_fast_firmware(mock_modbus_unit) -> None:
    """50 ms is 50 steps on the fast firmware."""
    mock_modbus_unit.holding[RETURN_TIME] = 0
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()

    applied = await settings.set_return_time(50)

    assert mock_modbus_unit.holding[RETURN_TIME] == 50
    assert applied == 50


async def test_the_delay_is_rounded_on_the_slow_firmware(mock_modbus_unit) -> None:
    """100 ms becomes two steps of 40 ms, and the method reports 80 ms."""
    mock_modbus_unit.holding[RETURN_TIME] = 0
    slow_on_probe(mock_modbus_unit)
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()

    applied = await settings.set_return_time(100)

    assert mock_modbus_unit.holding[RETURN_TIME] == 2
    assert applied == 80


async def test_the_slow_firmware_accepts_its_full_limit(mock_modbus_unit) -> None:
    """1000 ms is 25 steps on the slow firmware and 1000 on the fast one."""
    mock_modbus_unit.holding[RETURN_TIME] = 0
    slow_on_probe(mock_modbus_unit)
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()

    applied = await settings.set_return_time(1000)

    assert mock_modbus_unit.holding[RETURN_TIME] == 25
    assert applied == 1000


async def test_a_delay_above_the_limit_is_refused(mock_modbus_unit, writes) -> None:
    """1040 ms is refused before a frame."""
    mock_modbus_unit.holding[RETURN_TIME] = 0
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()
    writes.clear()

    with pytest.raises(ValueOutOfRangeError):
        await settings.set_return_time(1040)

    assert writes == []


async def test_a_step_that_was_not_stored_is_reported(mock_modbus_unit) -> None:
    """The verification compares the step count, not the milliseconds."""
    mock_modbus_unit.holding[RETURN_TIME] = 0
    settings = make_device(mock_modbus_unit).settings
    await settings.async_update()
    original = mock_modbus_unit.write_register

    async def store_another(address: int, value: int) -> None:
        await original(address, value + 1)

    mock_modbus_unit.write_register = store_another  # type: ignore[method-assign]

    with pytest.raises(ValueNotStoredError):
        await settings.set_return_time(50)
