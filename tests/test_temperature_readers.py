"""Temperature-reader families: maps, scale settings and write-only calibration."""

from __future__ import annotations

import inspect
from types import MappingProxyType

import pytest
from support import synthetic_family

from eletechsup_modbus_library import (
    MAX_MODBUS_ADDRESS,
    AnalogInputBlock,
    CorrectionKind,
    EletechsupDevice,
    Parity,
    ResetStyle,
    ResetUnitRequiredError,
    TemperatureResolution,
    UnknownModelError,
    UnsupportedOperationError,
    ValueOutOfRangeError,
    family_for,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_pt21a01 import (
    PT21A01Corrections,
    PT21A01Measurements,
    PT21A01Settings,
)
from eletechsup_modbus_library.families.family_pta9b01 import PTA9B01Block
from eletechsup_modbus_library.families.family_ptdnc04 import (
    PTDNC04Corrections,
    PTDNC04Measurements,
    PTDNC04Settings,
)
from eletechsup_modbus_library.families.family_ptdnc04.blocks import PTDNC04SettingsBlock


def test_address_ceiling_is_254() -> None:
    """PT21A01 documents 254; existing families keep their narrower ranges."""
    assert MAX_MODBUS_ADDRESS == 254
    assert family_for("pt21a01").max_address == 254
    assert family_for("r4d7g04").max_address == 248
    assert family_for("10ioaxx").max_address == 63


def test_pt21a01_models_share_one_family() -> None:
    """PT21A01 and PT22B01 differ by board, and each range is a profile."""
    models = profiles_for_family("pt21a01")

    assert [profile.model for profile in models] == [
        "PT21A01 A",
        "PT21A01 B",
        "PT22B01 A",
        "PT22B01 B",
    ]
    assert all(profile.family is models[0].family for profile in models)


def test_families_declare_their_quirks() -> None:
    """Correction kind, reset style and parity are family facts."""
    pt21 = family_for("pt21a01")
    assert pt21.correction is CorrectionKind.ABSOLUTE
    assert pt21.correction_readback is False
    assert pt21.reset_style is ResetStyle.FRAME
    assert pt21.reset_unit_id == 0xFF
    assert pt21.has_product_id is False

    ptdn = family_for("ptdnc04")
    assert ptdn.max_address == 247
    assert ptdn.correction_readback is False
    assert ptdn.reset_unit_id is None

    pta = family_for("pta9b01")
    assert pta.parity_codes == {}
    assert pta.reset_style is ResetStyle.SPEED_CODE
    assert pta.reset_code == 5
    assert pta.correction is CorrectionKind.ABSOLUTE

    clone = family_for("pta9b01_clone")
    assert clone.correction is CorrectionKind.OFFSET
    assert clone.reset_style is ResetStyle.NONE
    assert clone.parity_codes == {}


def test_components_expose_the_documented_ranges() -> None:
    """Ranges are contract, so tests pin the exact windows."""
    assert PT21A01Measurements.register_ranges == ((0x0000, 0x0000), (0x0020, 0x0020))
    assert PT21A01Corrections.register_ranges == ((0x0040, 0x0040), (0x0060, 0x0060))
    assert PT21A01Settings.register_ranges == ((0x00F9, 0x00FF),)

    assert PTDNC04Measurements.register_ranges == ((0x0000, 0x0003), (0x0020, 0x0023))
    assert PTDNC04Corrections.register_ranges == ((0x0040, 0x0043), (0x0060, 0x0063))
    assert PTDNC04Settings.register_ranges == ((0x00F3, 0x00FF),)

    assert PTA9B01Block.register_ranges == ((0x0000, 0x0006),)


async def test_pt21a01_fahrenheit_value(mock_modbus_unit) -> None:
    """In Fahrenheit mode the word is 0.1 °F; the value is passed through."""
    mock_modbus_unit.holding.update({0x0000: 795, 0x00F9: 1})
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))

    await device.async_update(device.settings)
    await device.async_update(device.analog_inputs)

    assert device.analog_inputs.inputs[0].value == pytest.approx(79.5)


async def test_pt21a01_reads_two_separate_words(mock_modbus_unit) -> None:
    """The gap between 0x0000 and 0x0020 is not readable; two requests are sent."""
    mock_modbus_unit.holding.update({0x0000: 219, 0x0020: 1001})
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))

    await device.async_update(device.analog_inputs)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x0000, 1),
        (0x0020, 1),
    ]
    assert [channel.key for channel in device.analog_inputs.inputs] == ["t", "r"]
    assert device.analog_inputs.inputs[0].value == pytest.approx(21.9)
    assert device.analog_inputs.inputs[1].value == pytest.approx(100.1)


async def test_ptdnc04_reads_eight_channels(mock_modbus_unit) -> None:
    """Four temperatures and four resistances are two requests, not eight."""
    mock_modbus_unit.holding.update(
        {
            0x0000: 300,
            0x0001: 301,
            0x0002: 302,
            0x0003: 303,
            0x0020: 1000,
            0x0021: 1001,
            0x0022: 1002,
            0x0023: 1003,
        }
    )
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTDNC04 A"))

    await device.async_update(device.analog_inputs)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x0000, 4),
        (0x0020, 4),
    ]
    assert [channel.key for channel in device.analog_inputs.inputs] == [
        "t0",
        "r0",
        "t1",
        "r1",
        "t2",
        "r2",
        "t3",
        "r3",
    ]
    assert device.analog_inputs.inputs[0].value == pytest.approx(30.0)
    assert device.analog_inputs.inputs[1].value == pytest.approx(100.0)
    assert device.analog_inputs.inputs[6].value == pytest.approx(30.3)


async def test_ptdnc04_resolution_changes_only_temperature(mock_modbus_unit) -> None:
    """0x00F5=1 decodes temperature at 0.01 °C; resistance stays at 0.1 Ω."""
    mock_modbus_unit.holding.update({0x0000: 300, 0x0020: 1001, 0x00F5: 1})
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTDNC04 A"))

    await device.async_update(device.settings)
    await device.async_update(device.analog_inputs)

    assert device.analog_inputs.inputs[0].value == pytest.approx(3.0)
    assert device.analog_inputs.inputs[1].value == pytest.approx(100.1)

    mock_modbus_unit.holding[0x00F5] = 0
    await device.async_update(device.settings)
    assert device.analog_inputs.inputs[0].value == pytest.approx(30.0)


async def test_ptdnc04_reserved_words_are_one_group(mock_modbus_unit) -> None:
    """0x00F6-0x00F9 stay four reserved words of one repeating group."""
    mock_modbus_unit.holding.update({0x00F6: 1, 0x00F7: 2, 0x00F8: 3, 0x00F9: 4})
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTDNC04 A"))

    await device.async_update(device.settings)

    reserved = device.settings._component.reserved
    assert len(reserved) == 4
    assert [word.value for word in reserved] == [1, 2, 3, 4]


async def test_ptdnc04_resolution_and_timeout_are_typed(mock_modbus_unit) -> None:
    """The family block writes its own settings through typed setters."""
    mock_modbus_unit.holding.update({0x00F3: 30, 0x00F5: 1})
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTDNC04 B"))
    settings = device.settings
    assert isinstance(settings, PTDNC04SettingsBlock)
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_update(settings)

    assert settings.resolution is TemperatureResolution.HUNDREDTH
    assert settings.timeout == 30

    await settings.set_resolution(TemperatureResolution.TENTH)
    await settings.set_timeout(45)

    assert [(event.address, event.values) for event in writes] == [(0x00F5, [0]), (0x00F3, [45])]
    assert settings.resolution is TemperatureResolution.TENTH
    assert settings.timeout == 45


async def test_write_only_correction_sends_one_frame_and_no_read(mock_modbus_unit) -> None:
    """A family without read-back must not try to verify the correction."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.analog_inputs.inputs[0].set_correction(1000)

    assert [(event.address, event.values) for event in writes] == [(0x0040, [1000])]
    assert mock_modbus_unit.read_events == []
    assert device.analog_inputs.inputs[0].correction is None


async def test_three_calibration_points_are_three_writes(mock_modbus_unit) -> None:
    """The library does not store or limit calibration points."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    for value in (1000, 1200, 1110):
        await device.analog_inputs.inputs[0].set_correction(value)

    assert [event.values for event in writes] == [[1000], [1200], [1110]]
    assert mock_modbus_unit.read_events == []


async def test_ptdnc04_calibration_is_three_writes_to_t0(mock_modbus_unit) -> None:
    """Each calibration point is one frame; the device accumulates them."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTDNC04 A"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    for value in (1000, 1200, 1110):
        await device.analog_inputs.inputs[0].set_correction(value)

    assert [(event.address, event.values) for event in writes] == [
        (0x0040, [1000]),
        (0x0040, [1200]),
        (0x0040, [1110]),
    ]
    assert mock_modbus_unit.read_events == []


async def test_ptdnc04_index_maps_the_quantity_arrays(mock_modbus_unit) -> None:
    """Even channels are temperatures and odd channels are resistances."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTDNC04 A"))
    writes = []
    mock_modbus_unit.holding.update({0x0000: 300, 0x0020: 1001})
    mock_modbus_unit.on_write(writes.append)

    await device.async_update(device.analog_inputs)
    await device.analog_inputs.inputs[1].set_correction(1200)

    assert device.analog_inputs.inputs[0].value == pytest.approx(30.0)
    assert device.analog_inputs.inputs[1].value == pytest.approx(100.1)
    assert [(event.address, event.values) for event in writes] == [(0x0060, [1200])]


async def test_pta9b01_and_clone_corrections_are_write_only(mock_modbus_unit) -> None:
    """Absolute and offset corrections both skip the read-back."""
    for model, address in (
        ("PTA9B01 B", 0x0004),
        ("PTA9B01 clone", 0x0004),
    ):
        device = EletechsupDevice(mock_modbus_unit, require_profile(model))
        writes = []
        mock_modbus_unit.on_write(writes.append)

        await device.analog_inputs.inputs[0].set_correction(1200)

        assert [(event.address, event.values) for event in writes] == [(address, [1200])]
        assert mock_modbus_unit.read_events == []


def test_ptdnc04_profiles_use_the_right_blocks(mock_modbus_unit) -> None:
    """The family builds the four-channel analog block and its own settings class."""
    profile = require_profile("PTDNC04 A")
    device = EletechsupDevice(mock_modbus_unit, profile)

    assert isinstance(device.analog_inputs, AnalogInputBlock)
    assert isinstance(device.settings, PTDNC04SettingsBlock)
    assert device.digital is None
    assert len(device.analog_inputs.inputs) == 8
    assert profile.analog_inputs[0].scale_values == ((0, 0.1), (1, 0.01))
    assert profile.analog_inputs[1].scale_values == ()


async def test_pt21a01_address_254_and_rejects_255(mock_modbus_unit) -> None:
    """The family accepts the documented 254 and rejects 255 before a frame."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert await device.settings.set_address(254) == 254
    assert [(event.address, event.values) for event in writes] == [(0x00FD, [254])]
    assert mock_modbus_unit.read_events == []

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_address(255)
    assert len(writes) == 1


async def test_pta9b01_has_no_parity_or_return_time(mock_modbus_unit) -> None:
    """The compact family has neither register, so both writes are refused."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTA9B01 B"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert device.profile.family.has_return_time is False
    with pytest.raises(UnsupportedOperationError):
        await device.settings.set_link(parity=Parity.NONE)
    with pytest.raises(UnsupportedOperationError):
        await device.settings.set_return_time(100)
    assert device.settings.return_time_ms is None
    assert writes == []


async def test_pta9b01_reset_is_speed_code_five(mock_modbus_unit) -> None:
    """PTA9B01 resets by writing 5 to 0x0003, not by a 0xFB frame."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTA9B01 B"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x0003, [5])]
    assert mock_modbus_unit.read_events == []


async def test_clone_has_no_factory_reset(mock_modbus_unit) -> None:
    """The clone's code 5 is 115200, so it has no software reset."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTA9B01 clone"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(UnsupportedOperationError):
        await device.settings.factory_reset()
    assert writes == []


async def test_pt21a01_reset_needs_the_special_unit(
    mock_modbus_unit, mock_modbus_connection
) -> None:
    """The frame targets 0xFF; without that unit no frame is sent."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ResetUnitRequiredError) as error:
        await device.settings.factory_reset()
    assert error.value.unit_id == 0xFF
    assert writes == []

    reset = mock_modbus_connection.for_unit(0xFF)
    await device.settings.factory_reset(reset_unit=reset)
    assert reset.holding[0x00FB] == 0


async def test_ptdnc04_resets_on_the_module_address(mock_modbus_unit) -> None:
    """PTDNC04 has no special reset unit; 0xFB is written on the device."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTDNC04 A"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x00FB, [0])]
    assert mock_modbus_unit.read_events == []


async def test_pt21a01_settings_are_one_block(mock_modbus_unit) -> None:
    """0x00F9-0x00FF is one request; the auto-report write is verified by it."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PT21A01 A"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_update(device.settings)
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x00F9, 7)]

    await device.settings.set_auto_report(2)

    assert [(event.address, event.values) for event in writes] == [(0x00FA, [2])]
    assert device.settings.auto_report_seconds == 2


async def test_pta9b01_reads_the_whole_block(mock_modbus_unit) -> None:
    """One request returns temperature, resistance and the settings fields."""
    mock_modbus_unit.holding.update({0x0000: 219, 0x0001: 1001, 0x0002: 7, 0x0003: 3})
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTA9B01 B"))

    await device.async_update(device.analog_inputs)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0000, 7)]
    assert device.analog_inputs.inputs[0].value == pytest.approx(21.9)
    assert device.analog_inputs.inputs[1].value == pytest.approx(100.1)


async def test_pta9b01_never_reads_above_the_map(mock_modbus_unit) -> None:
    """The diagnostic dump stays inside 0x0000-0x0006."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTA9B01 B"))

    await device.async_read_raw()

    assert {event.address for event in mock_modbus_unit.read_events} == {0x0000}


async def test_pta9b01_speed_is_changeable(mock_modbus_unit) -> None:
    """Only the 8N1 format is fixed; 19200 is code 4, not a reset."""
    mock_modbus_unit.holding[0x0003] = 3
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTA9B01 B"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.set_link(baudrate=19200)

    assert [(event.address, event.values) for event in writes] == [(0x0003, [4])]
    assert device.settings.baudrate == 19200


async def test_pta9b01_settings_are_one_block(mock_modbus_unit) -> None:
    """Address, speed and auto-report come with the same seven-register block."""
    mock_modbus_unit.holding.update({0x0002: 1, 0x0003: 3, 0x0006: 0})
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTA9B01 B"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_update(device.settings)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0000, 7)]

    await device.settings.set_auto_report(1)
    assert [(event.address, event.values) for event in writes] == [(0x0006, [1])]
    assert device.settings.auto_report_seconds == 1


async def test_pta9b01_address_247_and_248(mock_modbus_unit) -> None:
    """The compact family stops at 247 and refuses 248 before a frame."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTA9B01 B"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert await device.settings.set_address(247) == 247
    assert [(event.address, event.values) for event in writes] == [(0x0002, [247])]

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_address(248)
    assert len(writes) == 1


async def test_ptdnc04_address_and_return_time_limits(mock_modbus_unit) -> None:
    """The four-channel family stops at 247 and at 1000 ms of delay."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTDNC04 A"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    assert await device.settings.set_address(247) == 247
    assert [(event.address, event.values) for event in writes] == [(0x00FD, [247])]

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_address(248)

    await device.settings.set_return_time(1000)
    assert mock_modbus_unit.holding[0x00FC] == 1000
    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_return_time(1001)


def test_clone_is_an_offset_family_without_reset() -> None:
    """The clone's code 5 is a speed, not a reset; the family says so."""
    clone = family_for("pta9b01_clone")
    assert clone.correction is CorrectionKind.OFFSET
    assert clone.reset_style is ResetStyle.NONE
    assert clone.reset_code is None
    assert clone.correction_readback is False


async def test_clone_writes_115200_as_code_five(mock_modbus_unit) -> None:
    """The clone's non-standard code 5 is a speed, not a reset."""
    mock_modbus_unit.holding[0x0003] = 3
    device = EletechsupDevice(mock_modbus_unit, require_profile("PTA9B01 clone"))
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.set_link(baudrate=115200)

    assert [(event.address, event.values) for event in writes] == [(0x0003, [5])]
    assert device.settings.baudrate == 115200


def test_empty_parity_and_speed_reset_are_valid_family_facts() -> None:
    """A family without parity is accepted; a speed reset needs its code."""
    no_parity = synthetic_family(parity_codes=MappingProxyType({}))
    assert no_parity.parity_codes == {}

    with pytest.raises(ValueError, match="reset code"):
        synthetic_family(reset_style=ResetStyle.SPEED_CODE)
    with pytest.raises(ValueError, match="reset code"):
        synthetic_family(reset_style=ResetStyle.FRAME, reset_code=5)


def test_ptdnc04_device_keeps_the_sensor_type_out_of_the_api(mock_modbus_unit) -> None:
    """The sensor type is not a runtime choice any more: no profile declares variants."""
    profile = require_profile("PTDNC04 A")
    device = EletechsupDevice(mock_modbus_unit, profile)

    assert not hasattr(device, "variant")
    assert not hasattr(profile, "variants")
    assert "variant" not in inspect.signature(EletechsupDevice).parameters


def test_ptdnc04_device_requires_a_registered_model() -> None:
    """The sensor type is not guessed: only the registered models can be built."""
    with pytest.raises(UnknownModelError):
        require_profile("PTDNC04 C")


def test_a_variant_on_a_profile_without_one_is_rejected(mock_modbus_unit) -> None:
    """The removed argument is refused instead of being silently ignored."""
    with pytest.raises(TypeError):
        EletechsupDevice(
            mock_modbus_unit,
            require_profile("PT21A01 A"),
            variant="PT100",  # type: ignore[call-arg]
        )
