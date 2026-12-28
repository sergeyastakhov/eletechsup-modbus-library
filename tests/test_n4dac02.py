"""The N4DAC02 family: two voltage outputs, coefficients, link settings and reset."""

from __future__ import annotations

import pytest

from eletechsup_modbus_library import (
    FAMILY_N4DAC02,
    PROFILES,
    AnalogOutputBlock,
    AnalogOutputChannel,
    AnalogOutputSpec,
    EletechsupDevice,
    Parity,
    ResetStyle,
    SettingsBlock,
    UnsupportedOperationError,
    UnsupportedValueError,
    ValueOutOfRangeError,
    families,
    family_for,
    profile_for_model,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_n4dac02 import (
    N4DAC02Coefficients,
    N4DAC02Outputs,
    N4DAC02Settings,
)

PROFILE = require_profile("N4DAC02")


@pytest.fixture
def device(mock_modbus_unit) -> EletechsupDevice:
    """Return the N4DAC02 controller bound to the mocked unit."""
    return EletechsupDevice(mock_modbus_unit, PROFILE)


def test_family_declares_the_n4dac02_facts() -> None:
    """Address, speeds, reset and persistence follow the bench facts."""
    family = family_for("n4dac02")

    assert FAMILY_N4DAC02 is family
    assert "n4dac02" in families()
    assert family.parity_codes == {}
    assert (family.min_address, family.max_address) == (1, 254)
    assert family.baudrates == (1200, 2400, 4800, 9600, 19200)
    assert family.baudrate_codes == {1200: 0, 2400: 1, 4800: 2, 9600: 3, 19200: 4}
    assert (family.bus_delay_step_ms, family.max_return_time_steps) == (1, 255)
    assert family.address_writable is True
    assert family.address_applies_immediately is True
    assert family.baudrate_writable is True
    assert family.bus_settings_need_power_cycle is True
    assert family.has_product_id is False
    assert family.has_return_time is False
    assert family.reset_style is ResetStyle.SPEED_CODE
    assert family.reset_code == 5
    assert family.reset_unit_id is None
    assert family.correction is None
    assert family.setpoints_volatile is False


def test_one_profile_declares_both_voltage_outputs() -> None:
    """The profile has only outputs, with the tested raw bounds and a 0.01 V scale."""
    models = profiles_for_family("n4dac02")

    assert [profile.model for profile in models] == ["N4DAC02"]
    assert profile_for_model("N4DAC02") is PROFILE
    assert profile_for_product_id("n4dac02", 0) is None
    assert PROFILE.product_ids == ()
    assert (PROFILE.digital_inputs, PROFILE.digital_outputs) == (0, 0)
    assert (PROFILE.analog_inputs, PROFILE.pwm_outputs) == ((), ())
    assert [(channel.key, channel.terminal) for channel in PROFILE.analog_outputs] == [
        ("out_1", "O1"),
        ("out_2", "O2"),
    ]
    assert [
        (channel.minimum, channel.maximum, channel.scale) for channel in PROFILE.analog_outputs
    ] == [
        (0.05, 5.40, 0.01),
        (0.10, 10.25, 0.01),
    ]
    assert all(isinstance(channel, AnalogOutputSpec) for channel in PROFILE.analog_outputs)


def test_existing_profiles_have_no_analog_outputs() -> None:
    """Adding the output field leaves every earlier profile's data unchanged."""
    assert all(
        profile.analog_outputs == () for model, profile in PROFILES.items() if model != "N4DAC02"
    )


def test_components_declare_only_their_registers() -> None:
    """Setpoints, coefficients and settings use the three documented windows."""
    assert N4DAC02Outputs.register_ranges == ((0x0000, 0x0001),)
    assert N4DAC02Coefficients.register_ranges == ((0x0007, 0x0008),)
    assert N4DAC02Settings.register_ranges == ((0x000E, 0x000F),)


async def test_component_validators_reject_bad_addresses_and_words(mock_modbus_unit) -> None:
    """The components refuse values outside their writable declaration."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    settings = N4DAC02Settings(mock_modbus_unit)
    outputs = N4DAC02Outputs(mock_modbus_unit)

    with pytest.raises(ValueError, match=r"outside 1\.\.254"):
        await settings.write("address", 0)
    with pytest.raises(ValueError, match=r"outside 0\.\.5"):
        await settings.write("baudrate_code", 6)
    with pytest.raises(ValueError, match=r"outside 0\.\.65535"):
        await outputs.channels[0].write("value", 65536)

    assert writes == []


async def test_device_poll_reads_outputs_and_settings(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A full poll sends one setpoint FC03 and one settings FC03, nothing else."""
    mock_modbus_unit.holding.update({0x0000: 500, 0x0001: 1000, 0x000E: 1, 0x000F: 3})

    await device.async_update()

    assert [
        (event.address, event.count, event.register_type) for event in mock_modbus_unit.read_events
    ] == [(0x0000, 2, "holding"), (0x000E, 2, "holding")]
    block = device.analog_outputs
    assert isinstance(block, AnalogOutputBlock)
    assert all(isinstance(channel, AnalogOutputChannel) for channel in block.outputs)
    assert [channel.value for channel in block.outputs] == [5.0, 10.0]
    assert isinstance(device.settings, SettingsBlock)
    assert (device.settings.address, device.settings.baudrate) == (1, 9600)
    assert device.blocks.present() == (block, device.settings)


def test_family_has_no_digital_analog_inputs_or_pwm(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The module has only analog outputs and settings; missing blocks are None."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert device.digital is None
    assert device.analog_inputs is None
    assert device.pwm_outputs is None
    assert isinstance(device.analog_outputs, AnalogOutputBlock)
    assert device.blocks.present() == (device.analog_outputs, device.settings)
    assert mock_modbus_unit.read_events == []
    assert writes == []


async def test_address_accepts_one_through_254_without_readback(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A new address applies immediately; the old address cannot confirm it."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    settings = device.settings
    assert settings is not None

    assert await settings.set_address(1) == 1
    assert await settings.set_address(254) == 254
    assert [(event.address, event.values, event.function_code) for event in writes] == [
        (0x000E, [1], 6),
        (0x000E, [254], 6),
    ]
    assert mock_modbus_unit.read_events == []

    with pytest.raises(ValueOutOfRangeError):
        await settings.set_address(0)
    with pytest.raises(ValueOutOfRangeError):
        await settings.set_address(255)
    assert len(writes) == 2


@pytest.mark.parametrize(
    ("baudrate", "code"),
    [
        pytest.param(1200, 0, id="1200"),
        pytest.param(2400, 1, id="2400"),
        pytest.param(4800, 2, id="4800"),
        pytest.param(9600, 3, id="9600"),
        pytest.param(19200, 4, id="19200"),
    ],
)
async def test_speed_codes_zero_through_four_are_written_and_verified(
    mock_modbus_unit, device: EletechsupDevice, baudrate: int, code: int
) -> None:
    """Speed is a code, and the change takes effect after a power cycle."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    settings = device.settings
    assert settings is not None

    await settings.set_link(baudrate=baudrate)

    assert [(event.address, event.values, event.function_code) for event in writes] == [
        (0x000F, [code], 6)
    ]
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x000E, 2)]
    assert settings.baudrate == baudrate


async def test_unsupported_speed_is_refused_before_a_frame(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """38400 is outside the five documented speed codes."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(UnsupportedValueError):
        await device.settings.set_link(baudrate=38400)

    assert writes == []


async def test_parity_and_answer_delay_are_not_registers(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Attempts to write parity or delay fail before a frame; reads stay None."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    settings = device.settings
    assert settings is not None

    with pytest.raises(UnsupportedOperationError):
        await settings.set_link(parity=Parity.EVEN)
    with pytest.raises(UnsupportedOperationError):
        await settings.set_return_time(50)
    assert writes == []

    mock_modbus_unit.holding.update({0x000E: 1, 0x000F: 3})
    await settings.async_update()
    assert settings.product_id is None
    assert settings.return_time_ms is None
    assert settings.parity is None
    assert settings.writable_fields() == ()


async def test_factory_reset_writes_code_five_without_readback(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The reset is code 5 in the speed register and becomes active after a restart."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.factory_reset()

    assert [(event.address, event.values, event.function_code) for event in writes] == [
        (0x000F, [5], 6)
    ]
    assert mock_modbus_unit.read_events == []
