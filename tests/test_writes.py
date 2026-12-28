"""Writing relays, settings and link parameters."""

from __future__ import annotations

import pytest
from support import build_without_settings, synthetic_family, synthetic_profile

from eletechsup_modbus_library import (
    ChannelOutOfRangeError,
    EletechsupDevice,
    Parity,
    RelationMode,
    TemperatureUnit,
    UnsupportedOperationError,
    UnsupportedValueError,
    ValueNotStoredError,
    ValueOutOfRangeError,
    require_profile,
)
from eletechsup_modbus_library.families.family_pt21a01.blocks import PT21A01SettingsBlock

PROFILE = require_profile("10IOA04")

# A family whose serial interface stops at 19200, as N43VD04 documents.
NARROW = synthetic_profile(
    family=synthetic_family(key="n43vd04", baudrates=(1200, 2400, 4800, 9600, 19200)),
    model="TEST04",
    product_ids=(1004,),
)


@pytest.fixture
def device(mock_modbus_unit) -> EletechsupDevice:
    """Return a controller bound to the mocked unit."""
    return EletechsupDevice(mock_modbus_unit, PROFILE)


@pytest.fixture
def writes(mock_modbus_unit):
    """Collect every write the code under test performs."""
    events = []
    mock_modbus_unit.on_write(events.append)
    return events


async def test_set_output_uses_single_coil_write(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """A relay is switched by one coil write, not by a mask read-modify-write."""
    await device.digital.outputs[2].set(True)

    assert [(event.register_type, event.address, event.values) for event in writes] == [
        ("coil", 2, [True])
    ]
    assert writes[0].function_code == 0x05
    assert mock_modbus_unit.coil[2] is True


@pytest.mark.parametrize("channel", [-1, 4])
async def test_set_output_validates_channel(
    device: EletechsupDevice, writes: list, channel: int
) -> None:
    """A channel outside the model fails before any frame is sent."""
    with pytest.raises(ChannelOutOfRangeError):
        await device.digital.write_output(channel, on=True)
    assert writes == []


async def test_set_outputs_writes_whole_mask(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """The mask write is one register write."""
    await device.digital.set_outputs_mask(0b1001)

    assert [(event.register_type, event.address, event.values) for event in writes] == [
        ("holding", 0x0080, [0b1001])
    ]
    assert mock_modbus_unit.holding[0x0080] == 0b1001


@pytest.mark.parametrize("mask", [-1, 16])
async def test_set_outputs_validates_mask(
    device: EletechsupDevice, writes: list, mask: int
) -> None:
    """The mask must fit the model's outputs."""
    with pytest.raises(ValueOutOfRangeError):
        await device.digital.set_outputs_mask(mask)
    assert writes == []


async def test_set_relation_writes_and_verifies(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """Writing the relation mode is followed by a read-back."""
    await device.settings.async_update()
    writes.clear()
    await device.settings.set_relation(RelationMode.INTERLOCKING)

    assert [(event.address, event.values) for event in writes] == [(0x00FA, [2])]
    assert mock_modbus_unit.holding[0x00FA] == 2
    assert device.settings.relation is RelationMode.INTERLOCKING


async def test_set_relation_reports_ignored_write(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A device that acknowledges but keeps the old value is reported, not trusted."""
    await device.settings.async_update()

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 0

    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.settings.set_relation(RelationMode.MOMENTARY)
    assert error.value.field == "relation"
    assert error.value.requested == 3


@pytest.mark.parametrize(
    ("method", "value"),
    [
        pytest.param("set_auto_report", -1, id="auto-report-negative"),
        pytest.param("set_auto_report", 256, id="auto-report-above"),
        pytest.param("set_return_time", -1, id="return-time-negative"),
        pytest.param("set_return_time", 1001, id="return-time-above"),
    ],
)
async def test_value_ranges_are_checked_before_the_bus(
    device: EletechsupDevice, writes: list, method: str, value: int
) -> None:
    """Out-of-range values never reach the transport."""
    with pytest.raises(ValueOutOfRangeError):
        await getattr(device.settings, method)(value)
    assert writes == []


async def test_set_auto_report_and_return_time(device: EletechsupDevice, writes: list) -> None:
    """Both settings are written and read back."""
    await device.settings.async_update()
    writes.clear()
    await device.settings.set_auto_report(30)
    await device.settings.set_return_time(12)

    assert [(event.address, event.values) for event in writes] == [(0x00F8, [30]), (0x00FC, [12])]
    assert device.settings.auto_report_seconds == 30
    assert device.settings.return_time_ms == 12


async def test_a_writable_address_reports_a_write_the_device_ignored(
    mock_modbus_unit,
) -> None:
    """A device that keeps its old address is reported, not assumed to have moved."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 1

    device = EletechsupDevice(
        mock_modbus_unit,
        synthetic_profile(family=synthetic_family(address_writable=True)),
    )
    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.settings.set_address(5)
    assert error.value.field == "bus_address"
    assert (error.value.requested, error.value.stored) == (5, 1)


async def test_link_settings_need_at_least_one_value(device: EletechsupDevice) -> None:
    """Calling the method with nothing to write is a programming error."""
    with pytest.raises(ValueError, match="nothing to write"):
        await device.settings.set_link()


async def test_link_settings_reject_unknown_baudrate(
    device: EletechsupDevice, writes: list
) -> None:
    """A baud rate the protocol does not have is rejected."""
    with pytest.raises(UnsupportedValueError):
        await device.settings.set_link(baudrate=12345)
    assert writes == []


async def test_link_settings_reject_a_rate_the_family_lacks(mock_modbus_unit, writes: list) -> None:
    """The profile decides which rates are written, not the global code table."""
    device = EletechsupDevice(mock_modbus_unit, NARROW)

    with pytest.raises(UnsupportedValueError) as error:
        await device.settings.set_link(baudrate=38400)

    assert error.value.supported == NARROW.family.baudrates
    assert writes == []


async def test_link_settings_are_written_and_verified(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """Baud rate and parity are written, then the block is read back."""
    await device.settings.async_update()
    writes.clear()
    await device.settings.set_link(baudrate=19200, parity=Parity.EVEN)

    assert [(event.address, event.values) for event in writes] == [(0x00FE, [4]), (0x00FF, [2])]
    assert device.settings.baudrate == 19200
    assert device.settings.parity is Parity.EVEN
    assert mock_modbus_unit.read_events[-1].address == 0x00F7


async def test_link_settings_report_ignored_write(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A device that keeps its old baud rate is reported."""
    await device.settings.async_update()

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 3

    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.settings.set_link(baudrate=19200)
    assert error.value.field == "baudrate code"
    assert (error.value.requested, error.value.stored) == (4, 3)


async def test_factory_reset_is_written_once(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """The reset writes one register and does not read the settings back."""
    await device.settings.factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x00FB, [0])]
    assert mock_modbus_unit.read_events == []


async def test_field_validators_reject_bad_values(device: EletechsupDevice) -> None:
    """The declarative validators are a second line of defence."""
    component = device.settings._component
    with pytest.raises(ValueError, match="outside"):
        await component.write("relation", 9)
    with pytest.raises(ValueError, match="integer"):
        await component.write("relation", True)


async def test_link_settings_report_ignored_parity(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A device that keeps its old parity is reported."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 0

    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.settings.set_link(parity=Parity.EVEN)
    assert error.value.field == "parity code"
    assert (error.value.requested, error.value.stored) == (2, 0)


async def test_parity_codes_come_from_the_family(mock_modbus_unit, writes: list) -> None:
    """A family with reordered parity codes writes its own code for EVEN."""
    device = EletechsupDevice(
        mock_modbus_unit,
        synthetic_profile(family=synthetic_family(parity_codes={"N": 2, "O": 1, "E": 0})),
    )
    await device.settings.set_link(parity=Parity.EVEN)

    assert [(event.address, event.values) for event in writes] == [(0x00FF, [0])]
    assert device.settings.parity is Parity.EVEN


async def test_return_time_is_converted_with_the_family_step(
    mock_modbus_unit, writes: list
) -> None:
    """A 40 ms family stores 200 ms as five register units."""
    device = EletechsupDevice(
        mock_modbus_unit, synthetic_profile(family=synthetic_family(bus_delay_step_ms=40))
    )
    await device.settings.set_return_time(200)

    assert [(event.address, event.values) for event in writes] == [(0x00FC, [5])]
    assert device.settings.return_time_ms == 200


async def test_return_time_is_snapped_to_the_step(mock_modbus_unit, writes: list) -> None:
    """A delay is rounded down to the nearest 40 ms step before the bus."""
    device = EletechsupDevice(
        mock_modbus_unit, synthetic_profile(family=synthetic_family(bus_delay_step_ms=40))
    )
    applied = await device.settings.set_return_time(210)
    assert applied == 200
    assert [(event.address, event.values) for event in writes] == [(0x00FC, [5])]


async def test_return_time_is_limited_by_the_family(mock_modbus_unit, writes: list) -> None:
    """A 40 ms family with 25 steps stops at 1000 ms, as its document says."""
    narrow = synthetic_family(bus_delay_step_ms=40, max_return_time_steps=25)
    device = EletechsupDevice(mock_modbus_unit, synthetic_profile(family=narrow))

    await device.settings.set_return_time(1000)
    assert [(event.address, event.values) for event in writes] == [(0x00FC, [25])]

    writes.clear()
    with pytest.raises(ValueOutOfRangeError) as error:
        await device.settings.set_return_time(1040)
    assert (error.value.minimum, error.value.maximum) == (0, 1000)
    assert writes == []


async def test_family_without_service_block_skips_the_settings(
    mock_modbus_unit, writes: list
) -> None:
    """A family without the settings block never touches 0x00F7-0x00FF."""
    device = EletechsupDevice(
        mock_modbus_unit, synthetic_profile(family=synthetic_family(build=build_without_settings))
    )

    assert device.settings is None
    await device.async_update()
    assert [event.address for event in mock_modbus_unit.read_events] == [0x0080, 0x0090]
    assert writes == []


async def test_a_family_settings_field_is_written_by_its_setter(
    mock_modbus_unit, writes: list
) -> None:
    """The PT temperature unit is a typed setter on the family's settings class."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))
    settings = device.settings
    assert isinstance(settings, PT21A01SettingsBlock)

    await settings.set_temperature_unit(TemperatureUnit.FAHRENHEIT)

    assert [(event.address, event.values) for event in writes] == [(0x00F9, [1])]
    assert settings.temperature_unit is TemperatureUnit.FAHRENHEIT


async def test_a_family_settings_setter_refuses_a_plain_int(mock_modbus_unit, writes: list) -> None:
    """The typed setter rejects a bare number, so a wrong constant is caught at the call."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))

    with pytest.raises(ValueError, match="TemperatureUnit"):
        await device.settings.set_temperature_unit(1)
    assert writes == []


async def test_a_family_settings_write_reports_a_value_the_device_kept(
    mock_modbus_unit, writes: list
) -> None:
    """A device that acknowledges but keeps its old word is reported."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 0

    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))
    mock_modbus_unit.on_write(keep_old)

    with pytest.raises(ValueNotStoredError) as error:
        await device.settings.set_temperature_unit(TemperatureUnit.FAHRENHEIT)

    assert (error.value.field, error.value.requested, error.value.stored) == (
        "temperature_unit",
        1,
        0,
    )


async def test_a_family_without_a_setting_has_no_such_setter(mock_modbus_unit) -> None:
    """A family that has no resolution cannot be asked to write one at all."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))

    assert not hasattr(device.settings, "set_resolution")
    assert not hasattr(device.settings, "resolution")


async def test_settings_write_needs_the_block(mock_modbus_unit) -> None:
    """A family without settings has no block to write through."""
    device = EletechsupDevice(
        mock_modbus_unit, synthetic_profile(family=synthetic_family(build=build_without_settings))
    )

    assert device.settings is None
    with pytest.raises(AttributeError):
        await device.settings.set_relation(RelationMode.MOMENTARY)


async def test_factory_reset_field_accepts_only_zero(device: EletechsupDevice) -> None:
    """The reset register has no other meaning, so no other value is writable."""
    with pytest.raises(ValueError, match="outside"):
        await device.settings._component.write("factory_reset", 1)


async def test_output_write_has_no_channel_limit(mock_modbus_unit, writes: list) -> None:
    """A 32-channel model writes its last channel without any new code."""
    device = EletechsupDevice(
        mock_modbus_unit, synthetic_profile(digital_outputs=32, digital_inputs=32)
    )
    await device.digital.outputs[31].set(True)

    assert [(event.register_type, event.address, event.values) for event in writes] == [
        ("coil", 31, [True])
    ]

    with pytest.raises(ChannelOutOfRangeError):
        await device.digital.write_output(32, on=True)
    assert device.digital.outputs[-1] is device.digital.outputs[31]


async def test_unsupported_operation_error_is_kept_for_writes(device: EletechsupDevice) -> None:
    """A switch-driven family refuses the address write with the library error."""
    narrow = EletechsupDevice(
        device.modbus_unit,
        synthetic_profile(family=synthetic_family(address_writable=False)),
    )

    with pytest.raises(UnsupportedOperationError):
        await narrow.settings.set_address(5)


async def test_mask_write_rejects_a_non_integer(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """A boolean is not an output mask, even though Python counts it as an int."""
    with pytest.raises(ValueError, match="integer output mask"):
        await device.digital.set_outputs_mask(True)
    assert writes == []


async def test_an_analog_channel_is_checked_before_a_correction(
    mock_modbus_unit, writes: list
) -> None:
    """A correction for a channel the model lacks fails before any frame."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("N43VD04 10 V"))

    with pytest.raises(ChannelOutOfRangeError):
        await device.analog_inputs.write_correction(4, 1000)
    assert writes == []


async def test_a_pwm_channel_is_checked_before_a_setpoint(mock_modbus_unit, writes: list) -> None:
    """A setpoint for a channel the model lacks fails before any frame."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PWM8A04"))

    with pytest.raises(ChannelOutOfRangeError):
        await device.pwm_outputs.write_frequency(3, 1000)
    assert writes == []
