"""The R4D7G04 family: analog inputs, corrections and the link quirks."""

from __future__ import annotations

from dataclasses import replace

import pytest
from modbus_connection import ModbusExceptionError

import eletechsup_modbus_library.families as families_package
from eletechsup_modbus_library import (
    AnalogInputBlock,
    DeviceFamily,
    DigitalBlock,
    EletechsupDevice,
    Parity,
    RelationMode,
    ResetStyle,
    SettingsBlock,
    UnsupportedOperationError,
    ValueNotStoredError,
    ValueOutOfRangeError,
    family_for,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_r4d7g04 import (
    R4D7G04AnalogInputs,
    R4D7G04Corrections,
    R4D7G04Settings,
    R4D7G04State,
)

PROFILE = require_profile("R4D7G04")


@pytest.fixture
def device(mock_modbus_unit) -> EletechsupDevice:
    """Return the R4D7G04 controller bound to the mocked unit."""
    return EletechsupDevice(mock_modbus_unit, PROFILE)


def test_family_declares_the_r4d7g04_quirks() -> None:
    """Parity codes, step, address range and the missing Product ID are family facts."""
    family = family_for("r4d7g04")

    assert family.parity_codes == {"N": 0, "E": 1, "O": 2}
    assert family.bus_delay_step_ms == 40
    assert family.max_return_time_steps == 25
    assert (family.min_address, family.max_address) == (1, 248)
    assert family.address_writable is True
    assert family.address_applies_immediately is True
    assert family.has_product_id is False
    assert family.reset_unit_id is None
    assert family.reset_style is ResetStyle.SPEED_CODE
    assert family.reset_code == 8


def test_the_family_has_exactly_one_model() -> None:
    """A single-model family needs no model step in a form."""
    models = profiles_for_family("r4d7g04")

    assert [profile.model for profile in models] == ["R4D7G04"]
    assert profile_for_product_id("r4d7g04", 0) is None


def test_the_family_builds_the_analog_block(mock_modbus_unit) -> None:
    """The family decides which blocks exist; 10IOAXX has no analog block."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE)

    assert isinstance(device.digital, DigitalBlock)
    assert isinstance(device.analog_inputs, AnalogInputBlock)
    assert isinstance(device.settings, SettingsBlock)
    assert [channel.key for channel in device.analog_inputs.inputs] == ["i1", "v1", "v2"]

    ten = EletechsupDevice(mock_modbus_unit, require_profile("10IOA04"))
    assert ten.analog_inputs is None


async def test_state_poll_is_two_requests(mock_modbus_unit, device: EletechsupDevice) -> None:
    """0x0080 and 0x0090 are read separately; the gap between them is not readable."""
    mock_modbus_unit.holding[0x0080] = 0b0101
    mock_modbus_unit.holding[0x0090] = 0b10

    await device.async_update(device.digital)

    assert device.digital.outputs_mask == 0b0101
    assert device.digital.inputs_mask == 0b10
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x0080, 1),
        (0x0090, 1),
    ]


async def test_analog_poll_reads_one_block(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Three analog words are one request, and each channel decodes in its unit."""
    mock_modbus_unit.holding.update({0x00A0: 1004, 0x00A1: 500, 0x00A2: 1194})

    await device.async_update(device.analog_inputs)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x00A0, 3)]
    assert device.analog_inputs.inputs[0].key == "i1"
    assert device.analog_inputs.inputs[1].key == "v1"
    assert device.analog_inputs.inputs[2].key == "v2"
    assert device.analog_inputs.inputs[0].value == pytest.approx(10.04)
    assert device.analog_inputs.inputs[1].value == pytest.approx(5.0)
    assert device.analog_inputs.inputs[2].value == pytest.approx(11.94)


def test_analog_poll_refuses_a_family_without_channels(mock_modbus_unit) -> None:
    """10IOAXX has no analog block, so there is nothing to poll."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("10IOA04"))

    assert device.analog_inputs is None
    assert mock_modbus_unit.read_events == []


def test_analog_channel_bounds(device: EletechsupDevice) -> None:
    """The channel tuple is a plain sequence: an index outside it is an IndexError."""
    assert len(device.analog_inputs.inputs) == 3
    with pytest.raises(IndexError):
        device.analog_inputs.inputs[3]
    assert device.analog_inputs.inputs[-1] is device.analog_inputs.inputs[2]


async def test_correction_read_and_write(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A correction write is confirmed by reading the block back."""
    mock_modbus_unit.holding.update({0x00C0: 1000, 0x00C1: 1000, 0x00C2: 1000})

    await device.analog_inputs.async_update_corrections()
    assert device.analog_inputs.inputs[0].correction == 1000

    writes = []
    mock_modbus_unit.on_write(writes.append)
    await device.analog_inputs.inputs[0].set_correction(1250)

    assert [(event.address, event.values) for event in writes] == [(0x00C0, [1250])]
    assert device.analog_inputs.inputs[0].correction == 1250
    assert mock_modbus_unit.read_events[-1].address == 0x00C0


async def test_correction_reports_a_write_the_device_ignored(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A device that keeps the old coefficient is reported, not trusted."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 1000

    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.analog_inputs.inputs[1].set_correction(1250)
    assert error.value.field == "correction v1"
    assert (error.value.requested, error.value.stored) == (1250, 1000)


@pytest.mark.parametrize("value", [-1, 0x10000])
async def test_correction_value_is_checked_before_the_bus(
    device: EletechsupDevice, mock_modbus_unit, value: int
) -> None:
    """A coefficient outside the 16-bit register never reaches the transport."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    with pytest.raises(ValueError, match="outside"):
        await device.analog_inputs.inputs[0].set_correction(value)
    assert writes == []


async def test_auto_report_periods_are_independent(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The analog and discrete periods are separate registers."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.set_auto_report_ai(5)
    await device.settings.set_auto_report_di(3)

    assert [(event.address, event.values) for event in writes] == [
        (0x00F6, [5]),
        (0x00F8, [3]),
    ]
    settings = device.settings
    assert settings.auto_report_ai_seconds == 5
    assert settings.auto_report_di_seconds == 3
    assert settings.auto_report_seconds is None


async def test_single_period_setter_is_refused_on_this_family(
    device: EletechsupDevice, mock_modbus_unit
) -> None:
    """R4D7G04 has two periods, so the single-period method refuses by type."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    with pytest.raises(UnsupportedOperationError):
        await device.settings.set_auto_report(5)
    assert writes == []


async def test_settings_block_is_ten_registers(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The R4D7G04 settings block starts at 0x00F6 and holds ten words."""
    mock_modbus_unit.holding.update(
        {
            0x00F6: 0,
            0x00F8: 0,
            0x00FA: int(RelationMode.INTERLOCKING),
            0x00FC: 5,
            0x00FD: 7,
            0x00FE: 4,
            0x00FF: 1,
        }
    )

    await device.async_update(device.settings)

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x00F6, 10)
    ]
    settings = device.settings
    assert settings.return_time_ms == 200
    assert settings.address == 7
    assert settings.baudrate == 19200
    assert settings.parity is Parity.EVEN
    assert settings.product_id is None


async def test_parity_codes_are_the_family_ones(mock_modbus_unit) -> None:
    """Code 1 is even and code 2 is odd on this family, opposite to 10IOAXX."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE)

    await device.settings.set_link(parity=Parity.EVEN)
    assert mock_modbus_unit.holding[0x00FF] == 1

    await device.settings.set_link(parity=Parity.ODD)
    assert mock_modbus_unit.holding[0x00FF] == 2


async def test_return_time_uses_forty_millisecond_steps(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """200 ms is five register units; 1040 ms is outside the 25-step limit."""
    await device.settings.set_return_time(200)
    assert mock_modbus_unit.holding[0x00FC] == 5

    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_return_time(1040)


async def test_address_write_returns_the_new_address(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The address applies immediately, so nothing is read back through the old unit."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    result = await device.settings.set_address(248)

    assert result == 248
    assert [(event.address, event.values) for event in writes] == [(0x00FD, [248])]
    assert mock_modbus_unit.read_events == []


@pytest.mark.parametrize("address", [0, 249])
async def test_address_outside_the_documented_range(
    device: EletechsupDevice, mock_modbus_unit, address: int
) -> None:
    """249 is not declared even though the live module accepts it."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_address(address)
    assert writes == []


async def test_factory_reset_writes_speed_code_eight(mock_modbus_unit) -> None:
    """The reset is code 8 in 0x00FE on the module address."""
    device = EletechsupDevice(mock_modbus_unit, PROFILE)
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.settings.factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x00FE, [8])]
    assert mock_modbus_unit.read_events == []


async def test_factory_reset_ignores_the_reset_unit_parameter(
    mock_modbus_unit, mock_modbus_connection
) -> None:
    """The parameter stays in the signature, but this family needs no special unit."""
    reset_unit = mock_modbus_connection.for_unit(0xFF)
    writes = []
    reset_unit.on_write(writes.append)
    device = EletechsupDevice(mock_modbus_unit, PROFILE)

    await device.settings.factory_reset(reset_unit=reset_unit)

    assert writes == []
    assert mock_modbus_unit.holding[0x00FE] == 8
    assert mock_modbus_unit.read_events == []


async def test_factory_reset_does_not_touch_the_broadcast_register(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """0x00FB on the module address answers exception 02, so the reset never writes it."""
    mock_modbus_unit.fail_write(0x00FB, ModbusExceptionError.from_code(2, "illegal address"))

    await device.settings.factory_reset()

    assert mock_modbus_unit.holding[0x00FE] == 8


async def test_relays_and_mask_stay_within_four_channels(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Four relays: mask 15 is the last valid one, channel 4 does not exist."""
    await device.digital.set_outputs_mask(0b1111)
    assert mock_modbus_unit.holding[0x0080] == 0b1111

    with pytest.raises(ValueOutOfRangeError):
        await device.digital.set_outputs_mask(0b10000)
    with pytest.raises(IndexError):
        device.digital.outputs[4]


async def test_raw_dump_covers_analog_and_corrections(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Diagnostics see every block the family has."""
    mock_modbus_unit.holding.update({0x00A0: 1004, 0x00C0: 1250})

    raw = await device.async_read_raw()

    assert raw["holding"][0x00A0] == 1004
    assert raw["holding"][0x00C0] == 1250
    assert 0x00F6 in raw["holding"]


async def test_one_relay_is_written_as_a_coil(mock_modbus_unit, device: EletechsupDevice) -> None:
    """The default relay write is a single coil, not the whole mask."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.digital.outputs[2].set(True)

    assert [(event.register_type, event.address, event.values) for event in writes] == [
        ("coil", 2, [True])
    ]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("auto_report_ai", 256),
        ("auto_report_di", 256),
        ("relation", 9),
        ("return_time", 0x10000),
        ("address", 0),
        ("baudrate_code", 9),
        ("parity_code", 3),
        ("factory_reset", 1),
    ],
)
async def test_settings_validators_reject_bad_values(
    device: EletechsupDevice, field: str, value: int
) -> None:
    """The declarative validators are the second line of defence."""
    with pytest.raises(ValueError, match="outside"):
        await device.settings._component.write(field, value)


async def test_correction_validator_rejects_a_non_word(
    device: EletechsupDevice,
) -> None:
    """A correction is a 16-bit word, and a boolean is not a register value."""
    with pytest.raises(ValueError, match="outside"):
        await device.analog_inputs.inputs[0].set_correction(0x10000)
    with pytest.raises(ValueError, match="integer"):
        await device.analog_inputs.inputs[0].set_correction(True)


def test_analog_operations_are_refused_on_10ioaxx(mock_modbus_unit) -> None:
    """A family without the analog block has no poll and no correction."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("10IOA04"))

    assert device.analog_inputs is None
    assert mock_modbus_unit.read_events == []


def test_a_build_can_omit_the_settings_block(mock_modbus_unit) -> None:
    """Only the build function decides the blocks, so a build without settings has none."""
    family = DeviceFamily(
        key="r4d7g04-no-settings",
        name="R4D7G04 without settings",
        build=lambda unit, profile: replace(PROFILE.family.build(unit, profile), settings=None),
        min_address=1,
        max_address=248,
        has_product_id=False,
        parity_codes=PROFILE.family.parity_codes,
        bus_delay_step_ms=40,
        max_return_time_steps=25,
        address_writable=True,
        address_applies_immediately=True,
        reset_style=ResetStyle.SPEED_CODE,
        reset_code=8,
    )
    device = EletechsupDevice(mock_modbus_unit, replace(PROFILE, family=family))

    assert device.settings is None
    assert isinstance(device.analog_inputs, AnalogInputBlock)


def test_families_package_rejects_an_unknown_attribute() -> None:
    """The lazy family lookup fails with a normal AttributeError for a typo."""
    with pytest.raises(AttributeError):
        _ = families_package.NO_SUCH_FAMILY


async def test_link_settings_reject_an_unknown_parity(
    device: EletechsupDevice, mock_modbus_unit
) -> None:
    """A value outside the Parity enum never reaches the bus."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    with pytest.raises(ValueOutOfRangeError):
        await device.settings.set_link(parity=9)  # type: ignore[arg-type]
    assert writes == []


def test_component_ranges_are_the_documented_windows() -> None:
    """The declared ranges are the readable windows, so no gap is ever requested."""
    assert R4D7G04State.register_ranges == ((0x0080, 0x0080), (0x0090, 0x0090))
    assert R4D7G04AnalogInputs.register_ranges == ((0x00A0, 0x00A2),)
    assert R4D7G04Corrections.register_ranges == ((0x00C0, 0x00C2),)
    assert R4D7G04Settings.register_ranges == ((0x00F6, 0x00FF),)


async def test_analog_values_above_the_nominal_and_exact_current(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The reading is passed through, not clamped to the documented full scale."""
    mock_modbus_unit.holding.update({0x00A0: 1991, 0x00A1: 500, 0x00A2: 2688})

    await device.async_update(device.analog_inputs)

    assert device.analog_inputs.inputs[0].value == pytest.approx(19.91)
    assert device.analog_inputs.inputs[1].value == pytest.approx(5.0)
    assert device.analog_inputs.inputs[2].value == pytest.approx(26.88)


async def test_two_voltage_channels_with_the_same_reading_stay_distinct(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Equal values on V1 and V2 do not merge the channels."""
    mock_modbus_unit.holding.update({0x00A1: 500, 0x00A2: 500})

    await device.async_update(device.analog_inputs)

    assert device.analog_inputs.inputs[1].key == "v1"
    assert device.analog_inputs.inputs[2].key == "v2"
    assert device.analog_inputs.inputs[1].value == pytest.approx(5.0)
    assert device.analog_inputs.inputs[2].value == pytest.approx(5.0)


async def test_correction_is_not_applied_twice_by_the_library(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The device already applied the coefficient; the library only decodes the word."""
    mock_modbus_unit.holding.update({0x00A2: 983, 0x00C2: 2000})

    await device.async_update(device.analog_inputs)
    await device.analog_inputs.async_update_corrections()

    assert device.analog_inputs.inputs[2].value == pytest.approx(9.83)
    assert device.analog_inputs.inputs[2].correction == 2000


async def test_correction_survives_a_factory_reset(mock_modbus_unit) -> None:
    """The speed-code reset leaves the correction registers alone."""
    mock_modbus_unit.holding[0x00C0] = 1250
    device = EletechsupDevice(mock_modbus_unit, PROFILE)

    await device.settings.factory_reset()

    assert mock_modbus_unit.holding[0x00C0] == 1250


async def test_corrections_are_read_as_one_block(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The three coefficients are one request, like the analog words."""
    mock_modbus_unit.holding.update({0x00C0: 1000, 0x00C1: 1000, 0x00C2: 1000})

    await device.analog_inputs.async_update_corrections()

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x00C0, 3)]


async def test_auto_report_periods_stay_independent(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Writing the analog period leaves the discrete period alone."""
    await device.settings.set_auto_report_di(7)
    await device.settings.set_auto_report_ai(5)

    settings = device.settings
    assert settings.auto_report_ai_seconds == 5
    assert settings.auto_report_di_seconds == 7
