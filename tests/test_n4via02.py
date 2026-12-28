"""The N4VIA02 family: two measurement windows, calibration and no outputs."""

from __future__ import annotations

from dataclasses import replace

import pytest

from eletechsup_modbus_library import (
    CorrectionKind,
    DeviceFamily,
    EletechsupDevice,
    Parity,
    ServiceBlock,
    UnsupportedValueError,
    ValueOutOfRangeError,
    family_for,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_n4via02 import (
    N4VIA02Corrections,
    N4VIA02Measurements,
    N4VIA02Service,
    N4VIA02Settings,
)

PROFILE = require_profile("N4VIA02 2 A")


@pytest.fixture
def device(mock_modbus_unit) -> EletechsupDevice:
    """Return the N4VIA02 controller bound to the mocked unit."""
    return EletechsupDevice(mock_modbus_unit, PROFILE)


def test_family_declares_the_n4via02_quirks() -> None:
    """Link parameters, correction kind, reset and the missing Product ID are family facts."""
    family = family_for("n4via02")

    assert family.parity_codes == {"N": 0, "E": 1, "O": 2}
    assert family.bus_delay_step_ms == 1
    assert family.max_return_time_steps == 1000
    assert (family.min_address, family.max_address) == (1, 254)
    assert family.address_writable is True
    assert family.address_applies_immediately is True
    assert family.has_product_id is False
    assert family.has_return_time is True
    assert family.reset_unit_id is None
    assert family.correction is CorrectionKind.ABSOLUTE
    assert family.correction_readback is False


@pytest.mark.parametrize(
    ("model", "full_scale"),
    [
        ("N4VIA02 1 A", 1000.0),
        ("N4VIA02 2 A", 2000.0),
        ("N4VIA02 5 A", 5000.0),
    ],
)
def test_each_current_range_is_its_own_profile(model: str, full_scale: float) -> None:
    """The channels are current, current, voltage, voltage: register order, not pairs."""
    profile = require_profile(model)

    assert [channel.key for channel in profile.analog_inputs] == [
        "current_1",
        "current_2",
        "voltage_1",
        "voltage_2",
    ]
    assert [channel.terminal for channel in profile.analog_inputs] == [
        "I1-/O1-",
        "I2-/O2-",
        "I1±",
        "I2±",
    ]
    assert profile.analog_inputs[0].maximum == full_scale
    assert profile.analog_inputs[1].maximum == full_scale
    assert profile.analog_inputs[2].maximum == 30.0
    assert profile.analog_inputs[0].signed is True
    assert profile.analog_inputs[1].signed is True
    assert profile.analog_inputs[2].signed is False
    assert profile.analog_inputs[0].scale == 1.0
    assert profile.analog_inputs[2].scale == 0.01
    assert (profile.digital_inputs, profile.digital_outputs) == (0, 0)


def test_the_family_has_three_models_and_no_product_id() -> None:
    """The range is chosen by the board marking, so a Product ID lookup finds nothing."""
    models = profiles_for_family("n4via02")

    assert [profile.model for profile in models] == [
        "N4VIA02 1 A",
        "N4VIA02 2 A",
        "N4VIA02 5 A",
    ]
    assert profile_for_product_id("n4via02", 1000) is None


def test_versions_share_the_map_and_differ_only_in_full_scale() -> None:
    """Reading cannot tell 1 A from 5 A: the map is identical, only the limit changes."""
    one_a = require_profile("N4VIA02 1 A")
    five_a = require_profile("N4VIA02 5 A")

    assert one_a.family is five_a.family
    assert [(channel.key, channel.terminal, channel.scale) for channel in one_a.analog_inputs] == [
        (channel.key, channel.terminal, channel.scale) for channel in five_a.analog_inputs
    ]
    assert [channel.maximum for channel in one_a.analog_inputs] == [1000.0, 1000.0, 30.0, 30.0]
    assert [channel.maximum for channel in five_a.analog_inputs] == [5000.0, 5000.0, 30.0, 30.0]


def test_component_ranges_are_the_documented_windows() -> None:
    """The declared ranges are the readable windows, so no gap is ever requested."""
    assert N4VIA02Measurements.register_ranges == ((0x0000, 0x0001), (0x0020, 0x0021))
    assert N4VIA02Corrections.register_ranges == ((0x0040, 0x0041), (0x0060, 0x0061))
    assert N4VIA02Settings.register_ranges == ((0x00FA, 0x00FF),)
    assert N4VIA02Service.register_ranges == ((0x00A0, 0x00A3),)


async def test_analog_poll_is_two_requests(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The pairs cannot be joined: reading through the gap would be exception 02."""
    mock_modbus_unit.holding.update(
        {
            0x0000: 480,
            0x0001: 0xFFFE,
            0x0020: 498,
            0x0021: 3504,
        }
    )

    await device.async_update(device.analog_inputs)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x0000, 2),
        (0x0020, 2),
    ]
    assert device.analog_inputs.inputs[0].value == pytest.approx(480.0)
    assert device.analog_inputs.inputs[1].value == pytest.approx(-2.0)
    assert device.analog_inputs.inputs[2].value == pytest.approx(4.98)
    assert device.analog_inputs.inputs[3].value == pytest.approx(35.04)


async def test_current_is_signed_and_voltage_is_not(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """0xFFFF in the current register is -1 mA, not 65 535."""
    mock_modbus_unit.holding.update({0x0000: 0xFFFF, 0x0020: 0xFFFF})

    await device.async_update(device.analog_inputs)

    assert device.analog_inputs.inputs[0].value == pytest.approx(-1.0)
    assert device.analog_inputs.inputs[2].value == pytest.approx(655.35)


def test_state_poll_reads_nothing(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The model has no state block, so there is nothing to poll."""
    assert device.digital is None
    assert mock_modbus_unit.read_events == []


async def test_digital_outputs_are_refused(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A measurement-only model has no output block, so a write cannot happen."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert (PROFILE.digital_inputs, PROFILE.digital_outputs) == (0, 0)
    assert device.digital is None
    assert writes == []


async def test_correction_is_one_write_without_readback(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The family cannot read the calibration back, so the cache stays empty."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.analog_inputs.inputs[0].set_correction(1200)

    assert [(event.address, event.values) for event in writes] == [(0x0040, [1200])]
    assert mock_modbus_unit.read_events == []
    assert device.analog_inputs.inputs[0].correction is None


@pytest.mark.parametrize("value", [0, 0xFFFF])
async def test_calibration_accepts_any_register_word(
    device: EletechsupDevice, mock_modbus_unit, value: int
) -> None:
    """The library passes every 16-bit word; guarding the channel is the caller's job."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.analog_inputs.inputs[0].set_correction(value)

    assert [(event.address, event.values) for event in writes] == [(0x0040, [value])]
    assert mock_modbus_unit.read_events == []


@pytest.mark.parametrize("value", [-1, 0x10000])
async def test_calibration_word_is_checked_before_the_bus(
    device: EletechsupDevice, mock_modbus_unit, value: int
) -> None:
    """A value outside the 16-bit register is rejected by the generic check."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueError, match="outside"):
        await device.analog_inputs.inputs[0].set_correction(value)

    assert writes == []


async def test_settings_block_is_one_request(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The six settings words are read together and decoded into the settings block."""
    mock_modbus_unit.holding.update(
        {
            0x00FA: 0,
            0x00FB: 0,
            0x00FC: 0,
            0x00FD: 1,
            0x00FE: 4,
            0x00FF: 1,
        }
    )

    await device.async_update(device.settings)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x00FA, 6)]
    settings = device.settings
    assert settings.auto_report_seconds == 0
    assert settings.return_time_ms == 0
    assert settings.address == 1
    assert settings.baudrate == 19200
    assert settings.parity is Parity.EVEN
    assert settings.product_id is None


async def test_auto_report_is_written_and_verified(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The period lives in 0x00FA and the write is confirmed by reading the block."""
    await device.settings.set_auto_report(5)

    assert mock_modbus_unit.holding[0x00FA] == 5
    assert mock_modbus_unit.read_events[-1].address == 0x00FA
    assert mock_modbus_unit.read_events[-1].count == 6


async def test_polling_never_writes_the_auto_report_register(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The library does not switch the report off by itself; only the caller decides."""
    mock_modbus_unit.holding[0x00FA] = 10
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_update(device.settings)
    await device.async_update(device.analog_inputs)

    assert writes == []
    assert mock_modbus_unit.holding[0x00FA] == 10


@pytest.mark.parametrize("value", [-1, 256])
async def test_auto_report_is_bounded(
    device: EletechsupDevice, mock_modbus_unit, value: int
) -> None:
    """A period outside 0..255 never reaches the bus."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_auto_report(value)

    assert writes == []


@pytest.mark.parametrize(("milliseconds", "stored"), [(0, 0), (1000, 1000)])
async def test_return_time_is_milliseconds(
    mock_modbus_unit, device: EletechsupDevice, milliseconds: int, stored: int
) -> None:
    """The step is one millisecond, unlike the families that count 40 ms units."""
    await device.settings.set_return_time(milliseconds)

    assert mock_modbus_unit.holding[0x00FC] == stored


async def test_return_time_above_the_limit_is_refused(
    device: EletechsupDevice, mock_modbus_unit
) -> None:
    """The device stores 1000 for anything larger and answers exception 03."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_return_time(1500)

    assert writes == []


async def test_link_settings_are_written_and_verified(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Baud rate code 4 is 19200; parity code 1 is even on this family."""
    await device.settings.set_link(baudrate=19200, parity=Parity.EVEN)

    assert mock_modbus_unit.holding[0x00FE] == 4
    assert mock_modbus_unit.holding[0x00FF] == 1


async def test_link_settings_reject_an_unknown_rate(
    device: EletechsupDevice, mock_modbus_unit
) -> None:
    """A rate outside the family set is refused before a frame."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(UnsupportedValueError):
        await device.settings.set_link(baudrate=12345)

    assert writes == []


async def test_address_write_applies_immediately(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The device answers on the new address, so no read-back through the old one is made."""
    await device.settings.set_address(3)

    assert mock_modbus_unit.holding[0x00FD] == 3
    assert mock_modbus_unit.read_events == []


async def test_address_outside_the_range_is_refused(
    device: EletechsupDevice, mock_modbus_unit
) -> None:
    """Address 255 is a unit id, not a bus address."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_address(255)

    assert writes == []


async def test_service_block_is_read_only_on_demand(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """0x00A0-0x00A3 is not part of a poll; a caller reads it explicitly."""
    mock_modbus_unit.holding.update({0x00A0: 1000, 0x00A1: 1000, 0x00A2: 1000, 0x00A3: 1000})

    await device.async_update(device.analog_inputs)
    assert 0x00A0 not in [event.address for event in mock_modbus_unit.read_events]

    service = device.service
    assert isinstance(service, ServiceBlock)
    await service.async_update()

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x0000, 2),
        (0x0020, 2),
        (0x00A0, 4),
    ]
    assert [word.value for word in service.component.words] == [
        1000,
        1000,
        1000,
        1000,
    ]


async def test_factory_reset_uses_the_module_address(mock_modbus_unit) -> None:
    """The address frame works, so the broadcast 0xFF unit is not needed."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE)
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x00FB, [0])]
    assert mock_modbus_unit.read_events == []


async def test_register_validators_reject_bad_types_and_overflow(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The field validators reject a boolean and a word above 16 bits."""
    with pytest.raises(ValueError, match="integer"):
        await device.analog_inputs.inputs[0].set_correction(True)
    with pytest.raises(ValueError, match="outside"):
        await device.analog_inputs.inputs[0].set_correction(0x10000)

    await device.settings.factory_reset()

    assert mock_modbus_unit.holding[0x00FB] == 0


def test_a_build_can_omit_the_settings_block(mock_modbus_unit) -> None:
    """Only the build function decides the blocks, so a build without settings has none."""
    family = DeviceFamily(
        key="n4via02-no-settings",
        name="N4VIA02 without settings",
        build=lambda unit, profile: replace(PROFILE.family.build(unit, profile), settings=None),
        min_address=1,
        max_address=254,
        max_return_time_steps=1000,
        has_product_id=False,
        address_writable=True,
        address_applies_immediately=True,
        correction=CorrectionKind.ABSOLUTE,
        correction_readback=False,
    )
    device = EletechsupDevice(mock_modbus_unit, replace(PROFILE, family=family))

    assert device.settings is None
    assert isinstance(device.service, ServiceBlock)
