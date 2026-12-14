"""The 25IO family: two command sets, masks, writes, commands and settings."""

from __future__ import annotations

import pytest
from modbus_connection import IllegalFunctionError, ModbusTimeoutError

import eletechsup_modbus_library as library
from eletechsup_modbus_library import (
    DOControlCommand,
    EletechsupDevice,
    Parity,
    RelationMode,
    UnsupportedOperationError,
    ValueNotStoredError,
    ValueOutOfRangeError,
    family_for,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_25io import FAMILY_25IO, CommandSet

MODELS = [("25IOA08", 8, 2508), ("25IOB16", 16, 2516), ("25IOC32", 32, 2532)]

COMMAND_OUTPUTS = 0x0070
COMMAND_INPUTS = 0x00C0
COIL_OUTPUTS = 0x0080
COIL_INPUTS = 0x0090


def make_device(unit: object, model: str = "25IOA08") -> EletechsupDevice:
    """Bind a device of one 25IO model to the mocked unit."""
    return EletechsupDevice(unit, require_profile(model))  # type: ignore[arg-type]


@pytest.fixture
def command_set(mock_modbus_unit):
    """A module with M0 open: the coil read is refused with an illegal function."""
    mock_modbus_unit.fail_read(0x0000, IllegalFunctionError(), register_type="coil")
    return mock_modbus_unit


@pytest.fixture
def writes(mock_modbus_unit):
    """Collect every write the code under test performs."""
    events = []
    mock_modbus_unit.on_write(events.append)
    return events


@pytest.mark.parametrize(("model", "channels", "product"), MODELS)
def test_every_model_declares_its_channel_count(model: str, channels: int, product: int) -> None:
    """The three profiles differ only in the number of channels."""
    profile = require_profile(model)

    assert profile.family is FAMILY_25IO
    assert (profile.digital_inputs, profile.digital_outputs) == (channels, channels)
    assert profile.product_ids == (product,)
    assert (profile.analog_inputs, profile.pwm_channels) == ((), ())


def test_the_family_is_registered() -> None:
    """The registry finds the family by key and the model by Product ID."""
    assert [profile.model for profile in profiles_for_family("25io")] == [
        "25IOA08",
        "25IOB16",
        "25IOC32",
    ]
    assert family_for("25io") is FAMILY_25IO
    assert profile_for_product_id("25io", 2508) is not None
    assert profile_for_product_id("25io", 9999) is None


def test_the_public_api_names_the_family_but_not_its_enum() -> None:
    """The family is public; the command-set enum is a family detail."""
    assert "FAMILY_25IO" in library.__all__
    assert library.FAMILY_25IO is FAMILY_25IO
    assert "CommandSet" not in library.__all__
    assert not hasattr(library, "CommandSet")


async def test_the_command_set_is_unknown_before_the_first_poll(command_set) -> None:
    """Nothing is probed until the block is used."""
    device = make_device(command_set)

    assert device.digital.command_set is None


async def test_the_command_set_is_detected_by_a_refused_coil_read(command_set) -> None:
    """An illegal function means the module speaks the command set."""
    device = make_device(command_set)

    await device.digital.async_update()

    assert device.digital.command_set == CommandSet.COMMANDS
    assert device.digital.command_set == "commands"


async def test_the_coil_set_is_detected_by_an_answered_coil_read(mock_modbus_unit) -> None:
    """An answer to the coil read means the module speaks the coil set."""
    device = make_device(mock_modbus_unit)

    await device.digital.async_update()

    assert device.digital.command_set == CommandSet.COILS


async def test_a_silent_module_keeps_the_set_unknown(mock_modbus_unit) -> None:
    """A timeout is not a command set: it reaches the caller."""
    mock_modbus_unit.fail_requests(ModbusTimeoutError())
    device = make_device(mock_modbus_unit)

    with pytest.raises(ModbusTimeoutError):
        await device.digital.async_update()

    assert device.digital.command_set is None


async def test_the_command_set_reads_its_own_masks(command_set) -> None:
    """The command set reads 0x0070 and 0x00C0, one bit per channel."""
    command_set.holding[COMMAND_OUTPUTS] = 0b1010
    command_set.holding[COMMAND_INPUTS] = 0b01
    device = make_device(command_set)

    await device.digital.async_update()

    assert device.digital.outputs_mask == 0b1010
    assert device.digital.inputs_mask == 0b01
    assert device.digital.output_bit(1) is True
    assert device.digital.output_bit(0) is False
    assert device.digital.input_bit(0) is True


async def test_the_coil_set_reads_its_own_masks(mock_modbus_unit) -> None:
    """The coil set reads 0x0080 and 0x0090."""
    mock_modbus_unit.holding[COIL_OUTPUTS] = 0b0101
    mock_modbus_unit.holding[COIL_INPUTS] = 0b10
    device = make_device(mock_modbus_unit)

    await device.digital.async_update()

    assert device.digital.outputs_mask == 0b0101
    assert device.digital.inputs_mask == 0b10


async def test_an_output_is_switched_by_a_command(command_set, writes) -> None:
    """The command set writes 0x0100 and confirms the bit in the mask."""

    def update_mask(event) -> None:
        if event.register_type == "holding" and event.address == 0x0000:
            command_set.holding[COMMAND_OUTPUTS] = 1 if event.values == [0x0100] else 0

    command_set.on_write(update_mask)
    device = make_device(command_set)

    await device.digital.write_output(0, on=True)
    await device.digital.write_output(0, on=False)

    commands = [event.values for event in writes if event.address == 0x0000]
    assert commands == [[0x0100], [0x0200]]
    assert device.digital.output_bit(0) is False


async def test_a_command_the_module_ignored_is_reported(command_set) -> None:
    """A write that leaves the mask unchanged is a stored-value error."""
    device = make_device(command_set)

    with pytest.raises(ValueNotStoredError):
        await device.digital.write_output(0, on=True)


async def test_an_output_is_switched_by_a_coil(mock_modbus_unit, writes) -> None:
    """The coil set writes a coil instead of a command."""
    device = make_device(mock_modbus_unit)

    await device.digital.write_output(2, on=True)

    assert [event.values for event in writes if event.register_type == "coil"] == [[True]]
    assert mock_modbus_unit.coil[2] is True


async def test_the_whole_mask_is_written_as_commands(command_set, writes) -> None:
    """Every channel gets its command word in one frame, then the mask is read back."""

    def update_mask(event) -> None:
        if event.register_type == "holding" and event.function_code == 0x10:
            mask = 0
            for index, value in enumerate(event.values):
                if value == 0x0100:
                    mask |= 1 << index
            command_set.holding[COMMAND_OUTPUTS] = mask

    command_set.on_write(update_mask)
    device = make_device(command_set)

    await device.digital.set_outputs_mask(0b101)

    words = [event.values for event in writes if event.function_code == 0x10]
    assert words == [[0x0100, 0x0200, 0x0100, 0x0200, 0x0200, 0x0200, 0x0200, 0x0200]]
    assert device.digital.outputs_mask == 0b101


async def test_the_whole_mask_is_written_as_coils(mock_modbus_unit, writes) -> None:
    """The coil set writes the mask with one coil block."""

    def update_mask(event) -> None:
        if event.register_type == "coil" and event.function_code == 0x0F:
            mask = 0
            for index, value in enumerate(event.values):
                if value:
                    mask |= 1 << index
            mock_modbus_unit.holding[COIL_OUTPUTS] = mask

    mock_modbus_unit.on_write(update_mask)
    device = make_device(mock_modbus_unit)

    await device.digital.set_outputs_mask(0b101)

    blocks = [event.values for event in writes if event.function_code == 0x0F]
    assert blocks == [[True, False, True, False, False, False, False, False]]
    assert device.digital.outputs_mask == 0b101


async def test_a_command_is_written_in_the_command_set(command_set, writes) -> None:
    """Toggle and delay use the shared command codes."""
    device = make_device(command_set)
    await device.digital.async_update()

    await device.digital.send_command(1, DOControlCommand.TOGGLE)
    await device.digital.send_command(2, DOControlCommand.DELAY, delay_seconds=2)

    values = [event.values for event in writes if event.address in (1, 2)]
    assert values == [[0x0300], [0x0602]]


async def test_a_command_is_refused_in_the_coil_set(mock_modbus_unit, writes) -> None:
    """The coil set has no command registers, so nothing is sent."""
    device = make_device(mock_modbus_unit)
    await device.digital.async_update()

    with pytest.raises(UnsupportedOperationError):
        await device.digital.send_command(0, DOControlCommand.ON)

    assert writes == []


async def test_a_delay_needs_its_seconds(command_set) -> None:
    """DELAY without seconds and seconds without DELAY are rejected."""
    device = make_device(command_set)
    await device.digital.async_update()

    with pytest.raises(ValueError, match="delay_seconds"):
        await device.digital.send_command(0, DOControlCommand.DELAY)
    with pytest.raises(ValueError, match="delay_seconds"):
        await device.digital.send_command(0, DOControlCommand.ON, delay_seconds=2)


async def test_settings_are_read_with_their_codes(mock_modbus_unit) -> None:
    """The settings block decodes the codes of the family."""
    mock_modbus_unit.holding.update(
        {
            0x00F7: 2508,
            0x00F8: 30,
            0x00FA: 2,
            0x00FC: 100,
            0x00FD: 1,
            0x00FE: 4,
            0x00FF: 1,
        }
    )
    device = make_device(mock_modbus_unit)

    await device.settings.async_update()

    assert device.settings.product_id == 2508
    assert device.settings.auto_report_seconds == 30
    assert device.settings.relation is RelationMode.INTERLOCKING
    assert device.settings.return_time_ms == 100
    assert device.settings.address == 1
    assert device.settings.baudrate == 19200
    assert device.settings.parity is Parity.EVEN


async def test_the_link_is_written_with_the_live_parity_codes(mock_modbus_unit) -> None:
    """Code 1 is even parity, as the live module showed, not as the table says."""
    device = make_device(mock_modbus_unit)
    await device.settings.async_update()

    await device.settings.set_link(parity=Parity.EVEN)
    await device.settings.set_link(baudrate=19200)

    assert mock_modbus_unit.holding[0x00FF] == 1
    assert mock_modbus_unit.holding[0x00FE] == 4


async def test_the_address_cannot_be_written(mock_modbus_unit, writes) -> None:
    """The address is set by switches, so the call is refused before a frame."""
    device = make_device(mock_modbus_unit)
    await device.settings.async_update()

    with pytest.raises(UnsupportedOperationError):
        await device.settings.set_address(5)

    assert writes == []


async def test_the_delay_stops_at_the_byte_the_device_reads_back(mock_modbus_unit, writes) -> None:
    """255 ms is written; 256 and 1000 are refused before a frame."""
    device = make_device(mock_modbus_unit)
    await device.settings.async_update()

    await device.settings.set_return_time(255)
    assert mock_modbus_unit.holding[0x00FC] == 255

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_return_time(256)
    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_return_time(1000)

    assert [event.values for event in writes] == [[255]]


async def test_a_factory_reset_writes_the_reset_register(mock_modbus_unit, writes) -> None:
    """The reset is a zero written to 0x00FB at the device's own address."""
    device = make_device(mock_modbus_unit)
    await device.settings.async_update()

    await device.settings.factory_reset()

    assert [event.values for event in writes] == [[0]]


async def test_the_report_and_the_relation_are_written(mock_modbus_unit) -> None:
    """Auto-report and the input-output relation use their own registers."""
    device = make_device(mock_modbus_unit)
    await device.settings.async_update()

    await device.settings.set_auto_report(30)
    await device.settings.set_relation(RelationMode.OUTPUT_FOLLOWS_INPUT)

    assert mock_modbus_unit.holding[0x00F8] == 30
    assert mock_modbus_unit.holding[0x00FA] == 5


async def test_the_raw_dump_follows_the_command_set(command_set) -> None:
    """The dump of the command set carries the commands and the per-channel inputs."""
    device = make_device(command_set)
    await device.digital.async_update()

    raw = await device.digital.async_read_raw()

    holding = raw["holding"]
    assert set(holding) >= {0x0000, 0x001F, 0x0070, 0x0071, 0x0080, 0x009F, 0x00C0, 0x00C1}


async def test_the_raw_dump_follows_the_coil_set(mock_modbus_unit) -> None:
    """The dump of the coil set carries the two masks and no command registers."""
    device = make_device(mock_modbus_unit)
    await device.digital.async_update()

    raw = await device.digital.async_read_raw()

    holding = raw["holding"]
    assert set(holding) == {0x0080, 0x0081, 0x0090, 0x0091}
