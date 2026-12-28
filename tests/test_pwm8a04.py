"""The PWM8A04 family: three PWM channels, one settings window and a zero reset."""

from __future__ import annotations

from dataclasses import replace

import pytest

from eletechsup_modbus_library import (
    FAMILY_PWM8A04,
    ChannelOutOfRangeError,
    EletechsupDevice,
    Parity,
    PwmOutputBlock,
    PwmOutputSpec,
    ResetStyle,
    SettingsBlock,
    ValueNotStoredError,
    ValueOutOfRangeError,
    family_for,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_pwm8a04 import PWM8A04Settings

PROFILE = require_profile("PWM8A04")


@pytest.fixture
def device(mock_modbus_unit) -> EletechsupDevice:
    """Return the PWM8A04 controller bound to the mocked unit."""
    return EletechsupDevice(mock_modbus_unit, PROFILE)


def test_family_declares_the_pwm8a04_quirks() -> None:
    """Address, speed, parity, delay, reset and volatility are family facts."""
    family = family_for("pwm8a04")

    assert FAMILY_PWM8A04 is family
    assert (family.min_address, family.max_address) == (1, 247)
    assert family.baudrates == (1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200)
    assert family.baudrate_codes == {
        1200: 0,
        2400: 1,
        4800: 2,
        9600: 3,
        19200: 4,
        38400: 5,
        57600: 6,
        115200: 7,
    }
    assert family.parity_codes == {"N": 0, "E": 1, "O": 2}
    assert family.bus_delay_step_ms == 1
    assert family.max_return_time_steps == 1000
    assert family.address_writable is True
    assert family.address_applies_immediately is True
    assert family.has_product_id is False
    assert family.reset_style is ResetStyle.FRAME
    assert family.reset_unit_id is None
    assert family.setpoints_volatile is True


def test_one_profile_without_variants() -> None:
    """The board has one register map; the build options are not a variant."""
    models = profiles_for_family("pwm8a04")

    assert [profile.model for profile in models] == ["PWM8A04"]
    assert not hasattr(PROFILE, "variants")
    assert PROFILE.product_ids == ()
    assert profile_for_product_id("pwm8a04", 0) is None
    assert [channel.key for channel in PROFILE.pwm_outputs] == ["pwm_1", "pwm_2", "pwm_3"]
    assert [channel.terminal for channel in PROFILE.pwm_outputs] == ["P1", "P2", "P3"]
    assert [(channel.frequency_min, channel.frequency_max) for channel in PROFILE.pwm_outputs] == [
        (0, 20_000),
        (0, 20_000),
        (0, 20_000),
    ]
    assert [(channel.duty_min, channel.duty_max) for channel in PROFILE.pwm_outputs] == [
        (0, 100),
        (0, 100),
        (0, 100),
    ]


def test_the_family_has_no_state_and_one_pwm_block(mock_modbus_unit) -> None:
    """The family exposes frequencies, duties and the FB-FF window only."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE)

    assert isinstance(device.pwm_outputs, PwmOutputBlock)
    assert isinstance(device.settings, SettingsBlock)
    assert device.digital is None
    assert [channel.key for channel in device.pwm_outputs.outputs] == ["pwm_1", "pwm_2", "pwm_3"]
    assert PWM8A04Settings.register_ranges == ((0x00FB, 0x00FF),)


async def test_pwm_poll_is_two_fc03_windows(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Frequencies and duties are read apart; nothing else is requested."""
    mock_modbus_unit.holding.update({0x0000: 1000, 0x0001: 500, 0x0002: 20_000})
    mock_modbus_unit.holding.update({0x0070: 10, 0x0071: 50, 0x0072: 100})

    await device.async_update(device.pwm_outputs)

    assert [
        (event.address, event.count, event.register_type) for event in mock_modbus_unit.read_events
    ] == [(0x0000, 3, "holding"), (0x0070, 3, "holding")]
    assert [device.pwm_outputs.outputs[channel].frequency for channel in range(3)] == [
        1000,
        500,
        20_000,
    ]
    assert [device.pwm_outputs.outputs[channel].duty for channel in range(3)] == [10, 50, 100]


def test_setpoints_are_none_before_the_first_poll(device: EletechsupDevice) -> None:
    """Nothing is cached: a fresh object reports no values until it reads them."""
    assert device.pwm_outputs.outputs[0].frequency is None
    assert device.pwm_outputs.outputs[0].duty is None


async def test_frequency_write_is_one_fc06_and_verified(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A frequency is one register write, read back through its block."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.pwm_outputs.outputs[1].set_frequency(1500)

    assert [(event.address, event.values) for event in writes] == [(0x0001, [1500])]
    assert device.pwm_outputs.outputs[1].frequency == 1500


async def test_duty_write_is_one_fc06_and_verified(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A duty cycle is one register write, read back through its block."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.pwm_outputs.outputs[2].set_duty(37)

    assert [(event.address, event.values) for event in writes] == [(0x0072, [37])]
    assert device.pwm_outputs.outputs[2].duty == 37


async def test_a_lost_setpoint_is_not_stored(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A device that answers with another value makes the write fail."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 0

    mock_modbus_unit.on_write(keep_old)

    with pytest.raises(ValueNotStoredError):
        await device.pwm_outputs.outputs[0].set_frequency(1000)


@pytest.mark.parametrize(
    "hertz",
    [pytest.param(20_001, id="above"), pytest.param(-1, id="negative")],
)
async def test_frequency_out_of_range_never_reaches_the_bus(
    mock_modbus_unit, device: EletechsupDevice, hertz: int
) -> None:
    """The device answers code 03; the library refuses before a frame."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueError, match="outside"):
        await device.pwm_outputs.outputs[0].set_frequency(hertz)

    assert writes == []


@pytest.mark.parametrize(
    "percent",
    [pytest.param(101, id="above"), pytest.param(-1, id="negative")],
)
async def test_duty_out_of_range_never_reaches_the_bus(
    mock_modbus_unit, device: EletechsupDevice, percent: int
) -> None:
    """A duty cycle outside 0..100 is refused before a frame."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueError, match="outside"):
        await device.pwm_outputs.outputs[0].set_duty(percent)

    assert writes == []


async def test_settings_are_one_window(mock_modbus_unit, device: EletechsupDevice) -> None:
    """One FC03 on 0x00FB covers reset, delay, address, speed and parity."""
    mock_modbus_unit.holding.update({0x00FB: 0, 0x00FC: 250, 0x00FD: 7, 0x00FE: 4, 0x00FF: 1})

    await device.async_update(device.settings)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x00FB, 5)]
    settings = device.settings
    assert settings.return_time_ms == 250
    assert settings.address == 7
    assert settings.baudrate == 19200
    assert settings.parity is Parity.EVEN
    assert settings.product_id is None


async def test_return_time_uses_one_ms_steps(mock_modbus_unit, device: EletechsupDevice) -> None:
    """250 ms is 250 steps; above 1000 ms is refused before the bus."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.set_return_time(250)
    assert [(event.address, event.values) for event in writes] == [(0x00FC, [250])]

    writes.clear()
    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_return_time(1001)
    assert writes == []


async def test_address_applies_immediately_and_stops_at_247(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The write is not verified through the old address; 248 and 0 are refused."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert await device.settings.set_address(5) == 5
    assert [(event.address, event.values) for event in writes] == [(0x00FD, [5])]
    assert mock_modbus_unit.read_events == []

    assert await device.settings.set_address(247) == 247

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_address(248)
    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_address(0)


async def test_speed_and_parity_codes_follow_the_device(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """19200 is code 4; on this device even parity is 1 and odd parity is 2."""
    await device.settings.set_link(baudrate=19200)
    assert mock_modbus_unit.holding[0x00FE] == 4

    await device.settings.set_link(parity=Parity.EVEN)
    assert mock_modbus_unit.holding[0x00FF] == 1

    await device.settings.set_link(parity=Parity.ODD)
    assert mock_modbus_unit.holding[0x00FF] == 2


async def test_code_eight_is_a_reset_not_a_speed(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The speed register refuses 8 before a frame."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    settings = device.settings
    assert settings is not None

    with pytest.raises(ValueError, match=r"outside 0\.\.7"):
        await settings._component.write("baudrate_code", 8)

    assert writes == []


async def test_factory_reset_writes_zero_to_fb(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The reset is a frame at the module address, not a special unit."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x00FB, [0])]
    assert mock_modbus_unit.read_events == []


async def test_reset_register_accepts_only_zero(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Any other value answers code 03, so it is refused before a frame."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    settings = device.settings
    assert settings is not None

    with pytest.raises(ValueError, match=r"outside 0\.\.0"):
        await settings._component.write("factory_reset", 1)

    assert writes == []


def test_digital_state_and_writes_are_refused(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A PWM channel is not a bit: there is no digital block at all."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert device.digital is None
    assert mock_modbus_unit.read_events == []
    assert writes == []


async def test_channel_out_of_range(device: EletechsupDevice) -> None:
    """Three channels are numbered 0..2; the block refuses the one that is missing."""
    with pytest.raises(IndexError):
        _ = device.pwm_outputs.outputs[3]
    with pytest.raises(ChannelOutOfRangeError):
        await device.pwm_outputs.write_frequency(3, 1000)
    with pytest.raises(ChannelOutOfRangeError):
        await device.pwm_outputs.write_duty(3, 50)


def test_a_family_without_pwm_refuses(mock_modbus_unit) -> None:
    """A meter has no setpoints, so there is no block to write them to."""
    other = EletechsupDevice(mock_modbus_unit, require_profile("N43VD04 10 V"))

    assert other.pwm_outputs is None
    assert mock_modbus_unit.read_events == []


async def test_a_layout_without_pwm_blocks_refuses(mock_modbus_unit) -> None:
    """A profile that declares channels over a family without the block has no block."""
    profile = replace(
        require_profile("10IOA04"),
        model="10IOA04-PWM",
        pwm_outputs=(PwmOutputSpec(key="pwm_1", terminal="P1"),),
    )
    device = EletechsupDevice(mock_modbus_unit, profile)
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert device.pwm_outputs is None
    assert writes == []
