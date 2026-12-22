"""The RYR relay family: masks, coils, commands, settings and boundaries."""

from __future__ import annotations

import pytest
from support import synthetic_family, synthetic_profile

import eletechsup_modbus_library as library
from eletechsup_modbus_library import (
    FAMILY_RYR,
    ChannelOutOfRangeError,
    DigitalBlock,
    DOControlCommand,
    EletechsupDevice,
    Parity,
    UnsupportedOperationError,
    ValueOutOfRangeError,
    family_for,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families import family_ryr

MODELS = [("RYR404A", 4), ("RYR408B", 8), ("RYR416C", 16), ("RYR432D", 32)]


def test_public_api_has_do_commands_only() -> None:
    """The device API exposes DOControlCommand, not a family-specific enum."""
    assert library.DOControlCommand is DOControlCommand
    assert "DOControlCommand" in library.__all__
    assert "ControlCommand" not in library.__all__
    assert "RYRCommand" not in library.__all__
    assert not hasattr(library, "RYRCommand")
    assert "RYRCommand" not in family_ryr.__all__


def make_device(unit, model: str) -> EletechsupDevice:
    """Bind a device of one RYR model to the mocked unit."""
    return EletechsupDevice(unit, require_profile(model))


@pytest.fixture
def writes(mock_modbus_unit):
    """Collect every write the code under test performs."""
    events = []
    mock_modbus_unit.on_write(events.append)
    return events


@pytest.mark.parametrize(("model", "channels"), MODELS)
def test_every_model_declares_its_relay_count(model: str, channels: int) -> None:
    """The four profiles differ only in the number of relays."""
    profile = require_profile(model)

    assert profile.family is FAMILY_RYR
    assert (profile.digital_inputs, profile.digital_outputs) == (0, channels)
    assert profile.product_ids == ()
    assert (profile.analog_inputs, profile.pwm_channels) == ((), ())


def test_the_family_is_registered_and_has_no_product_id_lookup() -> None:
    """RYR is a family of its own, and a Product ID lookup cannot find it."""
    assert [profile.model for profile in profiles_for_family("ryr")] == [
        "RYR404A",
        "RYR408B",
        "RYR416C",
        "RYR432D",
    ]
    assert family_for("ryr") is FAMILY_RYR
    assert profile_for_product_id("ryr", 1) is None


def test_the_32_channel_profile_is_marked_as_unverified() -> None:
    """432D is documented, not bench-verified, and says so in its name."""
    profile = require_profile("RYR432D")

    assert profile.digital_outputs == 32
    assert "not bench-verified" in profile.name


@pytest.mark.parametrize(("model", "channels", "count"), [("RYR416C", 16, 1), ("RYR432D", 32, 2)])
async def test_the_digital_block_reads_the_mask_by_width(
    mock_modbus_unit, model: str, channels: int, count: int
) -> None:
    """A 16-channel profile reads one mask word; a 32-channel one reads two."""
    device = make_device(mock_modbus_unit, model)

    await device.async_update(device.digital)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x0080, count)
    ]
    assert len(device.digital.outputs) == channels


def test_the_family_declares_dip_address_and_speed() -> None:
    """The family facts are the ones the integration builds its dialog from."""
    assert FAMILY_RYR.key == "ryr"
    assert (FAMILY_RYR.min_address, FAMILY_RYR.max_address) == (1, 63)
    assert FAMILY_RYR.baudrates == (9600, 19200, 38400, 115200)
    assert FAMILY_RYR.baudrate_codes == {9600: 0, 19200: 1, 38400: 2, 115200: 3}
    assert FAMILY_RYR.parity_codes == {"N": 0, "E": 1, "O": 2}
    assert (FAMILY_RYR.bus_delay_step_ms, FAMILY_RYR.max_return_time_steps) == (40, 25)
    assert FAMILY_RYR.address_writable is False
    assert FAMILY_RYR.baudrate_writable is False
    assert FAMILY_RYR.has_product_id is False


async def test_four_channel_state_reads_one_mask_and_no_inputs(
    mock_modbus_unit, writes: list
) -> None:
    """One request reads the relay mask; the family has no input registers."""
    device = make_device(mock_modbus_unit, "RYR404A")
    mock_modbus_unit.holding[0x0080] = 0xFFF9

    await device.async_update(device.digital)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0080, 1)]
    digital = device.digital
    assert digital.outputs_mask == 0xFFF9
    assert digital.outputs[0].value is True
    assert digital.outputs[1].value is False
    assert digital.outputs[2].value is False
    assert digital.outputs[3].value is True
    with pytest.raises(IndexError):
        digital.outputs[4]
    assert digital.inputs_mask is None
    assert digital.inputs == ()
    with pytest.raises(IndexError):
        digital.inputs[0]
    assert writes == []


async def test_32_channel_state_joins_two_registers_in_one_request(mock_modbus_unit) -> None:
    """The high word is shifted into bits 16..31 of the one mask property."""
    device = make_device(mock_modbus_unit, "RYR432D")
    mock_modbus_unit.holding[0x0080] = 0x0001
    mock_modbus_unit.holding[0x0081] = 0x8000

    await device.async_update(device.digital)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0080, 2)]
    assert device.digital.outputs_mask == 0x80000001
    assert device.digital.outputs[0].value is True
    assert device.digital.outputs[31].value is True
    assert device.digital.outputs[16].value is False


async def test_16_channel_mask_write_uses_one_register(mock_modbus_unit, writes: list) -> None:
    """416C writes 0x0080 once and confirms it by reading the single mask."""
    device = make_device(mock_modbus_unit, "RYR416C")

    await device.digital.set_outputs_mask(0xFFFF)

    assert [
        (event.register_type, event.address, event.values, event.function_code) for event in writes
    ] == [("holding", 0x0080, [0xFFFF], 0x06)]
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0080, 1)]
    assert device.digital.outputs_mask == 0xFFFF


async def test_32_channel_mask_write_uses_one_fc16_and_confirms_both_words(
    mock_modbus_unit, writes: list
) -> None:
    """432D writes both mask registers in one request and reads them back together."""
    device = make_device(mock_modbus_unit, "RYR432D")

    await device.digital.set_outputs_mask(0x00010001)

    assert [
        (event.register_type, event.address, event.values, event.function_code) for event in writes
    ] == [("holding", 0x0080, [0x0001, 0x0001], 0x10)]
    assert mock_modbus_unit.holding[0x0080] == 0x0001
    assert mock_modbus_unit.holding[0x0081] == 0x0001
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0080, 2)]
    assert device.digital.outputs_mask == 0x00010001


async def test_one_coil_write_does_not_touch_neighbours(mock_modbus_unit, writes: list) -> None:
    """Switching channel 2 is one FC05 frame; other coils keep their state."""
    device = make_device(mock_modbus_unit, "RYR416C")
    mock_modbus_unit.coil[0] = True
    mock_modbus_unit.coil[1] = True
    mock_modbus_unit.coil[2] = False

    await device.digital.outputs[2].set(True)

    assert [
        (event.register_type, event.address, event.values, event.function_code) for event in writes
    ] == [("coil", 2, [True], 0x05)]
    assert mock_modbus_unit.coil[0] is True
    assert mock_modbus_unit.coil[1] is True
    assert mock_modbus_unit.coil[2] is True


@pytest.mark.parametrize(
    ("command", "code"),
    [
        (DOControlCommand.ON, 0x0100),
        (DOControlCommand.OFF, 0x0200),
        (DOControlCommand.TOGGLE, 0x0300),
        (DOControlCommand.INTERLOCK, 0x0400),
        (DOControlCommand.MOMENTARY, 0x0500),
    ],
)
async def test_channel_commands_write_the_channel_register(
    mock_modbus_unit, writes: list, command: DOControlCommand, code: int
) -> None:
    """Every plain command is one FC06 frame to the register named by the channel."""
    device = make_device(mock_modbus_unit, "RYR416C")

    await device.digital.send_command(3, command)

    assert [
        (event.register_type, event.address, event.values, event.function_code) for event in writes
    ] == [("holding", 3, [code], 0x06)]
    assert mock_modbus_unit.read_events == []


async def test_momentary_does_not_read_the_mask(mock_modbus_unit, writes: list) -> None:
    """A command whose effect appears later is not confirmed by an immediate read."""
    device = make_device(mock_modbus_unit, "RYR416C")

    await device.digital.send_command(0, DOControlCommand.MOMENTARY)

    assert len(writes) == 1
    assert mock_modbus_unit.read_events == []


@pytest.mark.parametrize(("seconds", "value"), [(0, 0x0600), (255, 0x06FF), (2, 0x0602)])
async def test_delay_packs_seconds_into_the_low_byte(
    mock_modbus_unit, writes: list, seconds: int, value: int
) -> None:
    """The delayed command is 0x0600 OR seconds and is sent once."""
    device = make_device(mock_modbus_unit, "RYR408B")

    await device.digital.send_command(1, DOControlCommand.DELAY, delay_seconds=seconds)

    assert [(event.address, event.values) for event in writes] == [(1, [value])]
    assert mock_modbus_unit.read_events == []


@pytest.mark.parametrize("seconds", [-1, 256])
async def test_delay_outside_zero_to_255_is_rejected_before_a_frame(
    mock_modbus_unit, writes: list, seconds: int
) -> None:
    """The low byte cannot represent a delay outside 0..255."""
    device = make_device(mock_modbus_unit, "RYR408B")

    with pytest.raises(ValueOutOfRangeError) as error:
        await device.digital.send_command(1, DOControlCommand.DELAY, delay_seconds=seconds)

    assert (error.value.field, error.value.minimum, error.value.maximum) == (
        "delay seconds",
        0,
        255,
    )
    assert writes == []


async def test_delay_requires_delay_seconds(mock_modbus_unit, writes: list) -> None:
    """A bare DELAY command would mean zero seconds, so it is a programming error."""
    device = make_device(mock_modbus_unit, "RYR408B")

    with pytest.raises(ValueError, match="requires delay_seconds"):
        await device.digital.send_command(1, DOControlCommand.DELAY)

    assert writes == []


async def test_other_commands_reject_delay_seconds(mock_modbus_unit, writes: list) -> None:
    """Only DELAY carries a delay; mixing it into ON would silently change the frame."""
    device = make_device(mock_modbus_unit, "RYR408B")

    with pytest.raises(ValueError, match="only valid with DELAY"):
        await device.digital.send_command(1, DOControlCommand.ON, delay_seconds=2)

    assert writes == []


async def test_raw_command_value_is_rejected_before_a_frame(mock_modbus_unit, writes: list) -> None:
    """A raw register code is not part of the family-independent API."""
    device = make_device(mock_modbus_unit, "RYR416C")

    with pytest.raises(ValueError, match="DOControlCommand"):
        await device.digital.send_command(0, 0x0900)  # type: ignore[arg-type]

    assert writes == []


@pytest.mark.parametrize(
    ("command", "value"),
    [(DOControlCommand.ALL_ON, 0x0700), (DOControlCommand.ALL_OFF, 0x0800)],
)
@pytest.mark.parametrize("channel", [0, 5])
async def test_global_commands_are_written_to_the_chosen_channel(
    mock_modbus_unit,
    writes: list,
    command: DOControlCommand,
    value: int,
    channel: int,
) -> None:
    """The caller chooses the channel; the firmware applies the command globally."""
    device = make_device(mock_modbus_unit, "RYR416C")

    await device.digital.send_command(channel, command)

    assert [(event.address, event.values) for event in writes] == [(channel, [value])]
    assert mock_modbus_unit.read_events == []


def test_global_command_has_no_separate_method(mock_modbus_unit) -> None:
    """There is one command path; the caller passes the channel explicitly."""
    device = make_device(mock_modbus_unit, "RYR416C")

    assert not hasattr(device.digital, "send_global_command")


async def test_settings_are_read_as_five_registers(mock_modbus_unit) -> None:
    """One request covers reset, return time, address, speed and parity."""
    device = make_device(mock_modbus_unit, "RYR416C")
    mock_modbus_unit.holding.update({0x00FB: 0, 0x00FC: 5, 0x00FD: 2, 0x00FE: 1, 0x00FF: 1})

    await device.async_update(device.settings)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x00FB, 5)]
    settings = device.settings
    assert settings.product_id is None
    assert not hasattr(settings, "auto_report_seconds")
    assert not hasattr(settings, "relation")
    assert settings.return_time_ms == 200
    assert settings.address == 2
    assert settings.baudrate == 19200
    assert settings.parity is Parity.EVEN


@pytest.mark.parametrize(("code", "rate"), [(0, 9600), (1, 19200), (2, 38400), (3, 115200)])
async def test_every_declared_speed_code_reads_back(mock_modbus_unit, code: int, rate: int) -> None:
    """The RYR code table is not the common one, so each code is checked."""
    device = make_device(mock_modbus_unit, "RYR404A")
    mock_modbus_unit.holding[0x00FE] = code

    await device.async_update(device.settings)

    assert device.settings.baudrate == rate


@pytest.mark.parametrize(
    ("code", "parity"),
    [(0, Parity.NONE), (1, Parity.EVEN), (2, Parity.ODD)],
)
async def test_parity_codes_follow_the_ryr_map(mock_modbus_unit, code: int, parity: Parity) -> None:
    """0 is none, 1 is even, 2 is odd on this family."""
    device = make_device(mock_modbus_unit, "RYR404A")
    mock_modbus_unit.holding[0x00FF] = code

    await device.async_update(device.settings)

    assert device.settings.parity is parity


async def test_return_time_uses_forty_millisecond_steps(mock_modbus_unit, writes: list) -> None:
    """200 ms is written as five register steps and read back as 200 ms."""
    device = make_device(mock_modbus_unit, "RYR416C")

    await device.settings.set_return_time(200)

    assert [(event.address, event.values) for event in writes] == [(0x00FC, [5])]
    assert device.settings.return_time_ms == 200


async def test_return_time_above_the_limit_is_rejected(mock_modbus_unit, writes: list) -> None:
    """1040 ms is 26 steps, one more than the register documents."""
    device = make_device(mock_modbus_unit, "RYR416C")

    with pytest.raises(ValueOutOfRangeError) as error:
        await device.settings.set_return_time(1040)

    assert (error.value.minimum, error.value.maximum) == (0, 1000)
    assert writes == []


async def test_return_time_is_snapped_to_the_step(mock_modbus_unit, writes: list) -> None:
    """A delay is rounded down to the nearest 40 ms step before the frame."""
    device = make_device(mock_modbus_unit, "RYR416C")

    applied = await device.settings.set_return_time(210)

    assert applied == 200
    assert [(event.address, event.values) for event in writes] == [(0x00FC, [5])]


async def test_parity_is_written_and_verified(mock_modbus_unit, writes: list) -> None:
    """Parity remains writable even though speed is not."""
    device = make_device(mock_modbus_unit, "RYR416C")

    await device.settings.set_link(parity=Parity.EVEN)

    assert [(event.address, event.values) for event in writes] == [(0x00FF, [1])]
    assert mock_modbus_unit.read_events[-1].address == 0x00FB
    assert device.settings.parity is Parity.EVEN


async def test_address_write_is_refused_before_a_frame(mock_modbus_unit, writes: list) -> None:
    """The address comes from DIP switches, so the library does not write it."""
    device = make_device(mock_modbus_unit, "RYR416C")

    with pytest.raises(UnsupportedOperationError) as error:
        await device.settings.set_address(2)

    assert error.value.operation == "bus address write"
    assert writes == []


async def test_speed_write_is_refused_before_a_frame(mock_modbus_unit, writes: list) -> None:
    """The speed comes from DIP switches, so the library does not write it."""
    device = make_device(mock_modbus_unit, "RYR416C")

    with pytest.raises(UnsupportedOperationError) as error:
        await device.settings.set_link(baudrate=19200)

    assert error.value.operation == "baudrate write"
    assert writes == []


async def test_factory_reset_is_one_write_without_readback(mock_modbus_unit, writes: list) -> None:
    """The reset writes zero to 0x00FB and does not read the changed settings."""
    device = make_device(mock_modbus_unit, "RYR416C")

    await device.settings.factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x00FB, [0])]
    assert mock_modbus_unit.read_events == []


@pytest.mark.parametrize(("model", "channels"), MODELS)
async def test_channel_bounds_hold_on_every_model(
    mock_modbus_unit, writes: list, model: str, channels: int
) -> None:
    """Neither the channel array nor the command API sends a channel the model lacks."""
    device = make_device(mock_modbus_unit, model)

    assert device.digital.outputs[-1] is device.digital.outputs[channels - 1]
    with pytest.raises(IndexError):
        device.digital.outputs[channels]
    for channel in (-1, channels):
        with pytest.raises(ChannelOutOfRangeError):
            await device.digital.send_command(channel, DOControlCommand.ON)

    assert writes == []


@pytest.mark.parametrize(("model", "channels"), MODELS)
async def test_mask_wider_than_the_model_is_refused(
    mock_modbus_unit, writes: list, model: str, channels: int
) -> None:
    """The width comes from the profile, not from the 16-bit register."""
    device = make_device(mock_modbus_unit, model)

    with pytest.raises(ValueOutOfRangeError):
        await device.digital.set_outputs_mask(1 << channels)

    assert writes == []


@pytest.mark.parametrize(("model", "channels"), MODELS)
async def test_last_channel_is_writable(
    mock_modbus_unit, writes: list, model: str, channels: int
) -> None:
    """The highest channel of every model is accepted."""
    device = make_device(mock_modbus_unit, model)

    await device.digital.outputs[channels - 1].set(True)

    assert [(event.address, event.values) for event in writes] == [(channels - 1, [True])]


async def test_a_mask_layout_refuses_commands(mock_modbus_unit, writes: list) -> None:
    """A family without command registers refuses a command before a frame."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("10IOA04"))

    assert isinstance(device.digital, DigitalBlock)
    with pytest.raises(UnsupportedOperationError):
        await device.digital.send_command(0, DOControlCommand.ON)
    assert not hasattr(device.digital, "send_global_command")
    assert writes == []


async def test_a_family_can_write_parity_but_not_speed(mock_modbus_unit, writes: list) -> None:
    """The flag blocks only the speed write; parity still reaches the bus."""
    family = synthetic_family(baudrate_writable=False)
    device = EletechsupDevice(mock_modbus_unit, synthetic_profile(family=family))

    with pytest.raises(UnsupportedOperationError):
        await device.settings.set_link(baudrate=19200)
    assert writes == []

    await device.settings.set_link(parity=Parity.EVEN)
    assert [(event.address, event.values) for event in writes] == [(0x00FF, [2])]


def test_baudrate_is_writable_by_default() -> None:
    """Existing families keep writing the speed without declaring anything."""
    assert synthetic_family().baudrate_writable is True
