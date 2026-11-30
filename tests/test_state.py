"""Reading the state masks and the settings block."""

from __future__ import annotations

import pytest
from modbus_connection import ModbusTimeoutError

from eletechsup_modbus_library import (
    ChannelOutOfRangeError,
    DeviceProfile,
    EletechsupDevice,
    MaskRegistersLayout,
    Parity,
    RelationMode,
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


async def test_state_reads_two_registers(mock_modbus_unit, device: EletechsupDevice) -> None:
    """One poll reads exactly the two mask registers, one request each."""
    mock_modbus_unit.holding[0x0080] = 0b1011
    mock_modbus_unit.holding[0x0090] = 0b0010

    await device.async_update_state()

    assert device.digital_outputs_mask == 0b1011
    assert device.digital_inputs_mask == 0b0010
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x0080, 1),
        (0x0090, 1),
    ]


@pytest.mark.parametrize(("channel", "expected"), [(0, True), (1, True), (2, False), (3, True)])
async def test_output_bit_order(
    mock_modbus_unit, device: EletechsupDevice, channel: int, expected: bool
) -> None:
    """Bit 0 is channel 0."""
    mock_modbus_unit.holding[0x0080] = 0b1011
    await device.async_update_state()
    assert device.digital_output(channel) is expected


async def test_input_bit_order(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Inputs use the same bit order as outputs."""
    mock_modbus_unit.holding[0x0090] = 0b0100
    await device.async_update_state()
    assert device.digital_input(2) is True
    assert device.digital_input(1) is False


def test_channel_out_of_range(device: EletechsupDevice) -> None:
    """A channel that does not exist on the model is a typed error."""
    with pytest.raises(ChannelOutOfRangeError):
        device.digital_output(4)
    with pytest.raises(ChannelOutOfRangeError):
        device.digital_input(-1)


async def test_settings_read_in_one_request(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The settings block is read as one nine-register request."""
    mock_modbus_unit.holding.update(
        {
            0x00F7: 1004,
            0x00F8: 0,
            0x00FA: int(RelationMode.MOMENTARY),
            0x00FB: 0,
            0x00FC: 20,
            0x00FD: 7,
            0x00FE: 4,
            0x00FF: int(Parity.EVEN),
        }
    )

    await device.async_update_settings()

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x00F7, 9)]
    snapshot = device.settings_snapshot
    assert snapshot.product_id == 1004
    assert snapshot.auto_report_seconds == 0
    assert snapshot.relation is RelationMode.MOMENTARY
    assert snapshot.return_time_ms == 20
    assert snapshot.address == 7
    assert snapshot.baudrate == 19200
    assert snapshot.parity is Parity.EVEN


async def test_unknown_codes_are_not_errors(mock_modbus_unit, device: EletechsupDevice) -> None:
    """An unknown relation, baud or parity code decodes to ``None``, not an exception."""
    mock_modbus_unit.holding.update({0x00FA: 9, 0x00FE: 9, 0x00FF: 9})

    await device.async_update_settings()

    assert device.relation is None
    assert device.baudrate is None
    assert device.parity is None


async def test_a_rate_the_family_lacks_reads_as_unknown(mock_modbus_unit) -> None:
    """A code outside the family's set is not decoded into a rate it never claimed."""
    mock_modbus_unit.holding[0x00FE] = 5  # 38400, which NARROW does not support
    device = EletechsupDevice(mock_modbus_unit, NARROW)

    await device.async_update_settings()

    assert device.baudrate is None


async def test_state_is_independent_of_relation(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Changing the relation mode does not change how masks are read."""
    mock_modbus_unit.holding[0x0080] = 0b0011
    mock_modbus_unit.holding[0x00FA] = int(RelationMode.INTERLOCKING)

    await device.async_update_state()
    await device.async_update_settings()

    assert device.digital_outputs_mask == 0b0011
    assert device.relation is RelationMode.INTERLOCKING


async def test_raw_dump_covers_state_and_settings(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The raw dump returns every read register keyed by address."""
    mock_modbus_unit.holding.update({0x0080: 1, 0x0090: 2, 0x00F7: 1004})

    raw = await device.async_read_raw()

    assert raw["holding"][0x0080] == 1
    assert raw["holding"][0x0090] == 2
    assert raw["holding"][0x00F7] == 1004
    assert 0x00FF in raw["holding"]


def test_readings_are_none_before_first_poll(device: EletechsupDevice) -> None:
    """Nothing is invented before the first read."""
    assert device.digital_outputs_mask is None
    assert device.digital_inputs_mask is None
    assert device.digital_output(0) is None
    assert device.digital_input(0) is None
    snapshot = device.settings_snapshot
    assert snapshot.product_id is None
    assert snapshot.relation is None
    assert snapshot.baudrate is None
    assert snapshot.parity is None


async def test_raw_dump_accepts_explicit_names(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The raw dump can be limited to one sub-system."""
    mock_modbus_unit.holding[0x0080] = 5
    raw = await device.async_read_raw(["state"])
    assert raw["holding"] == {0x0080: 5, 0x0090: 0}


async def test_transport_errors_are_not_wrapped(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A transport failure reaches the caller as the transport error."""
    mock_modbus_unit.fail_read(0x0080, ModbusTimeoutError("timeout"))
    with pytest.raises(ModbusTimeoutError):
        await device.async_update_state()
