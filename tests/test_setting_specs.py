"""SettingSpec and the public descriptions of numeric settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from modbus_connection.mock import MockModbusConnection

from eletechsup_modbus_library import (
    EletechsupDevice,
    SettingSpec,
    ValueNotStoredError,
    ValueOutOfRangeError,
    profiles_for_family,
)

if TYPE_CHECKING:
    from modbus_connection.mock import MockModbusUnit

RETURN_TIME_REGISTER = 0x00FC
PROBE = 26


def _device(family: str, unit: MockModbusUnit | None = None) -> EletechsupDevice:
    """Build a device for the first profile of one family."""
    return EletechsupDevice(
        unit or MockModbusConnection().for_unit(1), profiles_for_family(family)[0]
    )


def _spec(device: EletechsupDevice, name: str) -> SettingSpec:
    """Return one writable field from the public block API."""
    fields = device.settings.writable_fields()
    return next(spec for spec in fields if spec.name == name)


def slow_on_probe(unit: MockModbusUnit) -> MockModbusUnit:
    """Make writing 26 clear the delay register, as the slow firmware does."""
    original = unit.write_register

    async def write(address: int, value: int) -> None:
        await original(address, value)
        if address == RETURN_TIME_REGISTER and value == PROBE:
            unit.holding[RETURN_TIME_REGISTER] = 0

    unit.write_register = write  # type: ignore[method-assign]
    return unit


@pytest.mark.parametrize(
    ("family", "expected"),
    [
        pytest.param(
            "10ioaxx",
            [("auto_report", 0x00F8), ("return_time", 0x00FC)],
            id="10ioaxx",
        ),
        pytest.param(
            "25io",
            [("auto_report", 0x00F8), ("return_time", 0x00FC)],
            id="25io",
        ),
        pytest.param("n43vd04", [("return_time", 0x00FC)], id="n43vd04"),
        pytest.param(
            "n4aia",
            [("auto_report", 0x00F6), ("return_time", 0x00FC)],
            id="n4aia",
        ),
        pytest.param("n4dac02", [], id="n4dac02"),
        pytest.param(
            "n4via02",
            [("auto_report", 0x00FA), ("return_time", 0x00FC)],
            id="n4via02",
        ),
        pytest.param(
            "pt21a01",
            [("auto_report", 0x00FA), ("return_time", 0x00FC)],
            id="pt21a01",
        ),
        pytest.param("pta9b01", [("auto_report", 0x0006)], id="pta9b01"),
        pytest.param("pta9b01_clone", [("auto_report", 0x0006)], id="pta9b01-clone"),
        pytest.param(
            "ptdnc04",
            [("timeout", 0x00F3), ("auto_report", 0x00FA), ("return_time", 0x00FC)],
            id="ptdnc04",
        ),
        pytest.param("pwm8a04", [("return_time", 0x00FC)], id="pwm8a04"),
        pytest.param(
            "r4d7g04",
            [
                ("auto_report_ai", 0x00F6),
                ("auto_report_di", 0x00F8),
                ("return_time", 0x00FC),
            ],
            id="r4d7g04",
        ),
        pytest.param("ryr", [("return_time", 0x00FC)], id="ryr"),
    ],
)
def test_writable_fields_lists_the_numeric_settings_of_each_family(
    family: str, expected: list[tuple[str, int]]
) -> None:
    """Only the numeric settings the family has are described, in register order."""
    device = _device(family)

    assert [(spec.name, spec.address) for spec in device.settings.writable_fields()] == expected


def test_auto_report_spec_reports_seconds_and_raw_bounds() -> None:
    """The report period is 0..255 seconds and 0..255 raw words."""
    spec = _spec(_device("10ioaxx"), "auto_report")

    assert (spec.minimum, spec.maximum, spec.step, spec.unit) == (0.0, 255.0, 1.0, "s")
    assert (spec.raw_minimum, spec.raw_maximum, spec.integer) == (0, 255, True)


def test_timeout_spec_reports_the_word_range() -> None:
    """The PTDNC04 restart timeout accepts the whole unsigned word range."""
    spec = _spec(_device("ptdnc04"), "timeout")

    assert (spec.minimum, spec.maximum, spec.step, spec.unit) == (0.0, 65535.0, 1.0, "s")
    assert (spec.raw_minimum, spec.raw_maximum, spec.integer) == (0, 65535, True)


async def test_return_time_description_follows_the_detected_firmware(
    mock_modbus_unit: MockModbusUnit,
) -> None:
    """The step and raw limit change with the firmware; the physical limit stays 1000 ms."""
    slow_on_probe(mock_modbus_unit)
    device = _device("10ioaxx", mock_modbus_unit)

    fast = _spec(device, "return_time")
    assert (fast.minimum, fast.maximum, fast.step) == (0.0, 1000.0, 1.0)
    assert (fast.raw_minimum, fast.raw_maximum) == (0, 1000)

    await device.settings.async_update()
    slow = _spec(device, "return_time")
    assert (slow.minimum, slow.maximum, slow.step) == (0.0, 1000.0, 40.0)
    assert (slow.raw_minimum, slow.raw_maximum) == (0, 25)


def test_setting_spec_coerces_to_the_step_and_matches() -> None:
    """A 40 ms step snaps, rejects out-of-range values and matches within half a step."""
    spec = SettingSpec("delay", RETURN_TIME_REGISTER, 0.0, 1000.0, 40.0, "ms", 0, 25, True)

    assert spec.coerce(100) == 80
    assert spec.coerce(60) == 40
    assert spec.coerce(100.0) == 80
    assert spec.coerce("120") == 120
    assert spec.matches(80, 80) is True
    assert spec.matches(80, 59) is False
    assert spec.matches(80, None) is False

    with pytest.raises(ValueError, match="must be between"):
        spec.coerce(1040)
    with pytest.raises(ValueError, match="takes a number"):
        spec.coerce("not a number")
    with pytest.raises(ValueError, match="finite"):
        spec.coerce(float("inf"))


async def test_setter_uses_the_spec_and_reports_physical_bounds(
    mock_modbus_unit: MockModbusUnit,
) -> None:
    """An out-of-range delay is refused by the physical description before a frame."""
    device = _device("ryr", mock_modbus_unit)
    writes: list[object] = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueOutOfRangeError) as error:
        await device.settings.set_return_time(1040)

    assert (error.value.field, error.value.minimum, error.value.maximum) == (
        "return time",
        0,
        1000,
    )
    assert writes == []


async def test_setter_reports_a_value_that_was_not_stored(
    mock_modbus_unit: MockModbusUnit,
) -> None:
    """A validated value that the module does not keep is still a storage error."""
    device = _device("10ioaxx", mock_modbus_unit)

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 0

    mock_modbus_unit.on_write(keep_old)

    with pytest.raises(ValueNotStoredError) as error:
        await device.settings.set_auto_report(30)

    assert error.value.field == "auto_report"
    assert error.value.requested == 30
    assert error.value.stored == 0


def test_non_numeric_settings_have_no_setting_spec() -> None:
    """Mode and unit selections keep their typed API rather than a numeric description."""
    ptdnc04 = _device("ptdnc04")
    names = {spec.name for spec in ptdnc04.settings.writable_fields()}

    assert "resolution" not in names
    assert "temperature_unit" not in names
    assert "relation" not in names
