"""The N43VD04 family: four voltages, coefficient, settings and speed-code reset."""

from __future__ import annotations

import pytest

from eletechsup_modbus_library import (
    FAMILY_N43VD04,
    AnalogInputBlock,
    CorrectionKind,
    EletechsupDevice,
    Parity,
    ResetStyle,
    SettingsBlock,
    UnsupportedOperationError,
    UnsupportedValueError,
    ValueOutOfRangeError,
    families,
    family_for,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_n43vd04 import (
    N43VD04Corrections,
    N43VD04Measurements,
    N43VD04Settings,
)

PROFILE = require_profile("N43VD04 10 V")


@pytest.fixture
def device(mock_modbus_unit) -> EletechsupDevice:
    """Return the N43VD04 controller bound to the mocked unit."""
    return EletechsupDevice(mock_modbus_unit, PROFILE)


def test_family_declares_the_n43vd04_quirks() -> None:
    """Address, speed, delay, reset and correction are family facts."""
    family = family_for("n43vd04")

    assert FAMILY_N43VD04 is family
    assert "n43vd04" in families()
    assert family.parity_codes == {}
    assert (family.min_address, family.max_address) == (1, 254)
    assert family.baudrates == (1200, 2400, 4800, 9600, 19200)
    assert family.baudrate_codes == {1200: 0, 2400: 1, 4800: 2, 9600: 3, 19200: 4}
    assert family.bus_delay_step_ms == 40
    assert family.max_return_time_steps == 25
    assert family.address_writable is True
    assert family.address_applies_immediately is True
    assert family.has_product_id is False
    assert family.reset_style is ResetStyle.SPEED_CODE
    assert family.reset_code == 5
    assert family.reset_unit_id is None
    assert family.correction is CorrectionKind.COEFFICIENT
    assert family.correction_readback is True


def test_three_ranges_are_profiles_without_product_ids() -> None:
    """The range is a model, not a variant or a bus-readable value."""
    models = profiles_for_family("n43vd04")

    assert [profile.model for profile in models] == [
        "N43VD04 5 V",
        "N43VD04 10 V",
        "N43VD04 20 V",
    ]
    assert [profile.product_ids for profile in models] == [(), (), ()]
    assert [profile.analog_inputs[0].maximum for profile in models] == [5.0, 10.0, 20.0]
    assert profile_for_product_id("n43vd04", 2508) is None
    assert [channel.key for channel in PROFILE.analog_inputs] == [
        "voltage_1",
        "voltage_2",
        "voltage_3",
        "voltage_4",
    ]
    assert [channel.terminal for channel in PROFILE.analog_inputs] == ["V1", "V2", "V3", "V4"]


def test_the_family_has_no_state_and_one_settings_window(mock_modbus_unit) -> None:
    """The family exposes voltages, coefficients and the FB-FE window only."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE)

    assert isinstance(device.analog_inputs, AnalogInputBlock)
    assert isinstance(device.settings, SettingsBlock)
    assert device.digital is None
    assert len(device.analog_inputs.inputs) == 4
    assert N43VD04Measurements.register_ranges == ((0x0000, 0x0003),)
    assert N43VD04Corrections.register_ranges == ((0x0070, 0x0073),)
    assert N43VD04Settings.register_ranges == ((0x00FB, 0x00FE),)


async def test_analog_poll_is_one_fc03_window(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Four voltages come in one holding request; no FC04 mirror is touched."""
    mock_modbus_unit.holding.update({0x0000: 1003, 0x0001: 499, 0x0002: 498, 0x0003: 1322})

    await device.async_update(device.analog_inputs)

    assert [
        (event.address, event.count, event.register_type) for event in mock_modbus_unit.read_events
    ] == [(0x0000, 4, "holding")]
    assert [device.analog_inputs.inputs[channel].value for channel in range(4)] == [
        10.03,
        4.99,
        4.98,
        13.22,
    ]


async def test_negative_polarity_is_unsigned_data(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A reverse input can look like a positive high voltage; no sign is invented."""
    mock_modbus_unit.holding[0x0000] = 1228

    await device.async_update(device.analog_inputs)

    assert device.analog_inputs.inputs[0].value == pytest.approx(12.28)


async def test_correction_is_read_back_and_not_multiplied_twice(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The device applies K; the library returns the already-corrected 6.24 V."""
    mock_modbus_unit.holding.update({0x0070 + offset: 1000 for offset in range(4)})
    await device.analog_inputs.async_update_corrections()
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0070, 4)]

    writes = []
    mock_modbus_unit.on_write(writes.append)
    await device.analog_inputs.inputs[0].set_correction(1250)
    assert [(event.address, event.values) for event in writes] == [(0x0070, [1250])]
    assert device.analog_inputs.inputs[0].correction == 1250

    mock_modbus_unit.holding[0x0000] = 624
    await device.async_update(device.analog_inputs)
    assert device.analog_inputs.inputs[0].value == pytest.approx(6.24)


async def test_settings_are_one_window_without_ff(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The block is FB-FE; parity and Product ID are absent."""
    mock_modbus_unit.holding.update({0x00FB: 0, 0x00FC: 2, 0x00FD: 1, 0x00FE: 3})

    await device.async_update(device.settings)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x00FB, 4)]
    settings = device.settings
    assert settings.return_time_ms == 80
    assert settings.address == 1
    assert settings.baudrate == 9600
    assert settings.parity is None
    assert settings.product_id is None
    assert not hasattr(settings, "auto_report_seconds")


async def test_parity_write_is_refused(mock_modbus_unit, device: EletechsupDevice) -> None:
    """There is no parity register, so no frame may be sent."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(UnsupportedOperationError):
        await device.settings.set_link(parity=Parity.NONE)

    assert writes == []


async def test_address_254_and_rejects_255(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The tested upper address is 254; the broadcast address is refused."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert await device.settings.set_address(254) == 254
    assert [(event.address, event.values) for event in writes] == [(0x00FD, [254])]
    assert mock_modbus_unit.read_events == []

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_address(255)
    assert len(writes) == 1


async def test_return_time_uses_40_ms_steps(mock_modbus_unit, device: EletechsupDevice) -> None:
    """80 ms is two steps; above 1000 ms is rejected before the bus."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.set_return_time(80)
    assert [(event.address, event.values) for event in writes] == [(0x00FC, [2])]
    writes.clear()
    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_return_time(1040)
    assert writes == []


async def test_speed_write_accepts_only_the_five_rates(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Code 5 is a reset, not a speed; codes above 5 are rejected before the bus."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.set_link(baudrate=19200)
    assert [(event.address, event.values) for event in writes] == [(0x00FE, [4])]

    writes.clear()
    with pytest.raises(UnsupportedValueError):
        await device.settings.set_link(baudrate=38400)
    assert writes == []


async def test_factory_reset_uses_speed_code_five(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The reset is the speed code, not a special unit or the 0xFB register."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x00FE, [5])]
    assert mock_modbus_unit.read_events == []


async def test_speed_codes_above_five_are_rejected(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The device normalizes 6-10 to 5; the library refuses them before a frame."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    settings = device.settings
    assert settings is not None

    with pytest.raises(ValueError, match=r"outside 0\.\.5"):
        await settings._component.write("baudrate_code", 6)

    assert writes == []


def test_no_digital_state_or_writes(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The family has no state block, so neither a poll nor a digital write exists."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert device.digital is None
    assert mock_modbus_unit.read_events == []
    assert writes == []
