"""Writing relays, settings and link parameters."""

from __future__ import annotations

import pytest

from eletechsup_modbus_library import (
    ChannelOutOfRangeError,
    DeviceProfile,
    EletechsupDevice,
    MaskRegistersLayout,
    Parity,
    RelationMode,
    UnsupportedOperationError,
    UnsupportedValueError,
    ValueNotStoredError,
    ValueOutOfRangeError,
    require_profile,
)

PROFILE = require_profile("10IOA04")

# A family whose serial interface stops at 19200, as N43VD04 documents.
NARROW = DeviceProfile(
    family="test",
    model="TEST04",
    name="TEST04",
    layout=MaskRegistersLayout,
    digital_inputs=4,
    digital_outputs=4,
    product_ids=(1004,),
    baudrates=(1200, 2400, 4800, 9600, 19200),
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
    await device.async_set_digital_output(2, on=True)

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
        await device.async_set_digital_output(channel, on=True)
    assert writes == []


async def test_set_outputs_writes_whole_mask(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """The mask write is one register write."""
    await device.async_write_digital_outputs_mask(0b1001)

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
        await device.async_write_digital_outputs_mask(mask)
    assert writes == []


async def test_set_relation_writes_and_verifies(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """Writing the relation mode is followed by a read-back."""
    await device.async_set_relation(RelationMode.INTERLOCKING)

    assert [(event.address, event.values) for event in writes] == [(0x00FA, [2])]
    assert mock_modbus_unit.holding[0x00FA] == 2
    assert device.relation is RelationMode.INTERLOCKING


async def test_set_relation_reports_ignored_write(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A device that acknowledges but keeps the old value is reported, not trusted."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 0

    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.async_set_relation(RelationMode.MOMENTARY)
    assert error.value.field == "relation"
    assert error.value.requested == 3


@pytest.mark.parametrize(
    ("method", "value"),
    [
        ("async_set_auto_report", -1),
        ("async_set_auto_report", 256),
        ("async_set_return_time", -1),
        ("async_set_return_time", 256),
        ("async_write_bus_address", 0),
        ("async_write_bus_address", 64),
    ],
)
async def test_value_ranges_are_checked_before_the_bus(
    device: EletechsupDevice, writes: list, method: str, value: int
) -> None:
    """Out-of-range values never reach the transport."""
    with pytest.raises(ValueOutOfRangeError):
        await getattr(device, method)(value)
    assert writes == []


async def test_set_auto_report_and_return_time(device: EletechsupDevice, writes: list) -> None:
    """Both settings are written and read back."""
    await device.async_set_auto_report(30)
    await device.async_set_return_time(12)

    assert [(event.address, event.values) for event in writes] == [(0x00F8, [30]), (0x00FC, [12])]
    assert device.settings_snapshot.auto_report_seconds == 30
    assert device.settings_snapshot.return_time_ms == 12


async def test_bus_address_write_reports_dip_model(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """On a DIP-addressed model the write is acknowledged but not stored."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 1

    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.async_write_bus_address(5)
    assert error.value.field == "bus_address"
    assert (error.value.requested, error.value.stored) == (5, 1)


async def test_link_settings_need_at_least_one_value(device: EletechsupDevice) -> None:
    """Calling the method with nothing to write is a programming error."""
    with pytest.raises(ValueError, match="nothing to write"):
        await device.async_write_link_settings()


async def test_link_settings_reject_unknown_baudrate(
    device: EletechsupDevice, writes: list
) -> None:
    """A baud rate the protocol does not have is rejected."""
    with pytest.raises(UnsupportedValueError):
        await device.async_write_link_settings(baudrate=12345)
    assert writes == []


async def test_link_settings_reject_a_rate_the_family_lacks(mock_modbus_unit, writes: list) -> None:
    """The profile decides which rates are written, not the global code table."""
    device = EletechsupDevice(mock_modbus_unit, NARROW)

    with pytest.raises(UnsupportedValueError) as error:
        await device.async_write_link_settings(baudrate=38400)

    assert error.value.supported == NARROW.baudrates
    assert writes == []


async def test_link_settings_are_written_and_verified(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """Baud rate and parity are written, then the block is read back."""
    await device.async_write_link_settings(baudrate=19200, parity=Parity.EVEN)

    assert [(event.address, event.values) for event in writes] == [(0x00FE, [4]), (0x00FF, [2])]
    snapshot = device.settings_snapshot
    assert snapshot.baudrate == 19200
    assert snapshot.parity is Parity.EVEN
    assert mock_modbus_unit.read_events[-1].address == 0x00F7


async def test_link_settings_report_ignored_write(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A device that keeps its old baud rate is reported."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 3

    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.async_write_link_settings(baudrate=19200)
    assert error.value.field == "baudrate code"
    assert (error.value.requested, error.value.stored) == (4, 3)


async def test_factory_reset_is_written_once(
    mock_modbus_unit, device: EletechsupDevice, writes: list
) -> None:
    """The reset writes one register and does not read the settings back."""
    await device.async_factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x00FB, [0])]
    assert mock_modbus_unit.read_events == []


async def test_field_validators_reject_bad_values(device: EletechsupDevice) -> None:
    """The declarative validators are a second line of defence."""
    with pytest.raises(ValueError, match="outside"):
        await device.settings.write("relation", 9)
    with pytest.raises(ValueError, match="integer"):
        await device.settings.write("relation", True)


async def test_link_settings_report_ignored_parity(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A device that keeps its old parity is reported."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 0

    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.async_write_link_settings(parity=Parity.EVEN)
    assert error.value.field == "parity code"
    assert (error.value.requested, error.value.stored) == (2, 0)


def _profile(**overrides: object):
    """Build a synthetic profile for behaviour that 10IOAXX does not exercise."""
    base: dict[str, object] = {
        "family": "synthetic",
        "model": "SYNTH01",
        "name": "SYNTH01",
        "layout": MaskRegistersLayout,
        "digital_inputs": 2,
        "digital_outputs": 2,
        "product_ids": (1,),
    }
    return DeviceProfile(**{**base, **overrides})  # type: ignore[arg-type]


async def test_parity_codes_come_from_the_profile(mock_modbus_unit, writes: list) -> None:
    """A family with reordered parity codes writes its own code for EVEN."""
    device = EletechsupDevice(
        mock_modbus_unit,
        _profile(parity_codes={"N": 2, "O": 1, "E": 0}),
    )
    await device.async_write_link_settings(parity=Parity.EVEN)

    assert [(event.address, event.values) for event in writes] == [(0x00FF, [0])]
    assert device.parity is Parity.EVEN


async def test_return_time_is_converted_with_the_profile_step(
    mock_modbus_unit, writes: list
) -> None:
    """A 40 ms family stores 200 ms as five register units."""
    device = EletechsupDevice(mock_modbus_unit, _profile(bus_delay_step_ms=40))
    await device.async_set_return_time(200)

    assert [(event.address, event.values) for event in writes] == [(0x00FC, [5])]
    assert device.settings_snapshot.return_time_ms == 200


async def test_return_time_must_be_a_multiple_of_the_step(mock_modbus_unit, writes: list) -> None:
    """A delay the register cannot express is rejected before the bus."""
    device = EletechsupDevice(mock_modbus_unit, _profile(bus_delay_step_ms=40))
    with pytest.raises(ValueError, match="multiple of 40"):
        await device.async_set_return_time(210)
    assert writes == []


async def test_profile_without_service_block_skips_the_settings(
    mock_modbus_unit, writes: list
) -> None:
    """A profile without the settings block never touches 0x00F7-0x00FF."""
    device = EletechsupDevice(mock_modbus_unit, _profile(has_service_block=False))

    assert device.settings is None
    await device.async_update_settings()
    assert mock_modbus_unit.read_events == []

    with pytest.raises(UnsupportedOperationError):
        await device.async_set_relation(RelationMode.MOMENTARY)
    with pytest.raises(UnsupportedOperationError):
        await device.async_write_link_settings(parity=Parity.EVEN)
    with pytest.raises(UnsupportedOperationError):
        await device.async_factory_reset()
    assert writes == []


async def test_factory_reset_field_accepts_only_zero(device: EletechsupDevice) -> None:
    """The reset register has no other meaning, so no other value is writable."""
    with pytest.raises(ValueError, match="outside"):
        await device.settings.write("factory_reset", 1)


async def test_output_write_has_no_channel_limit(mock_modbus_unit, writes: list) -> None:
    """A 32-channel model writes its last channel without any new code."""
    device = EletechsupDevice(mock_modbus_unit, _profile(digital_outputs=32, digital_inputs=32))
    await device.async_set_digital_output(31, on=True)

    assert [(event.register_type, event.address, event.values) for event in writes] == [
        ("coil", 31, [True])
    ]

    with pytest.raises(ChannelOutOfRangeError):
        await device.async_set_digital_output(32, on=True)
