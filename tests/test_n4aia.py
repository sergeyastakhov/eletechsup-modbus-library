"""The N4AIA family: repeating input arrays, coefficients and settings."""

from __future__ import annotations

import pytest
from support import synthetic_family, synthetic_profile

from eletechsup_modbus_library import (
    FAMILY_N4AIA,
    ChannelOutOfRangeError,
    CorrectionKind,
    DOControlCommand,
    EletechsupDevice,
    Parity,
    ResetStyle,
    UnsupportedOperationError,
    ValueOutOfRangeError,
    families,
    family_for,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_n4aia import (
    N4AIAAnalog08,
    N4AIAAnalog16,
    N4AIAAnalog24,
    N4AIACorrections08,
    N4AIACorrections16,
    N4AIACorrections24,
    N4AIALayout,
    N4AIASettings,
)
from eletechsup_modbus_library.profiles import AnalogChannel

PROFILE = require_profile("N4AIA08")


@pytest.fixture
def device(mock_modbus_unit) -> EletechsupDevice:
    """Return the N4AIA08 controller bound to the mocked unit."""
    return EletechsupDevice(mock_modbus_unit, PROFILE)


def test_family_declares_the_n4aia_quirks() -> None:
    """Link, correction and reset facts are declared on the family."""
    family = family_for("n4aia")

    assert FAMILY_N4AIA is family
    assert "n4aia" in families()
    assert family.parity_codes == {"N": 0, "E": 1, "O": 2}
    assert family.bus_delay_step_ms == 40
    assert family.max_return_time_steps == 25
    assert (family.min_address, family.max_address) == (1, 248)
    assert family.address_writable is True
    assert family.address_applies_immediately is True
    assert family.has_product_id is True
    assert family.reset_style is ResetStyle.FRAME
    assert family.correction is CorrectionKind.COEFFICIENT
    assert family.correction_readback is True


def test_the_family_has_three_models_with_product_ids() -> None:
    """Product IDs are resolved inside the family, not globally."""
    models = profiles_for_family("n4aia")

    assert [profile.model for profile in models] == ["N4AIA08", "N4AIB16", "N4AIC24"]
    assert [profile.product_ids for profile in models] == [(2508,), (2516,), (2524,)]
    assert profile_for_product_id("n4aia", 2508) is models[0]
    assert profile_for_product_id("n4aia", 2516) is models[1]
    assert profile_for_product_id("n4aia", 2524) is models[2]


@pytest.mark.parametrize(
    ("model", "currents", "voltages"),
    [("N4AIA08", 8, 0), ("N4AIB16", 15, 1), ("N4AIC24", 22, 2)],
)
def test_profiles_generate_channels_in_register_order(
    model: str, currents: int, voltages: int
) -> None:
    """Current keys come first, then voltage keys; terminals come from the board."""
    profile = require_profile(model)
    expected_current = [f"current_{number}" for number in range(1, currents + 1)]
    expected_voltage = [f"voltage_{number}" for number in range(1, voltages + 1)]

    assert [channel.key for channel in profile.analog_inputs] == expected_current + expected_voltage
    assert [channel.terminal for channel in profile.analog_inputs] == [
        *(f"I{number}" for number in range(1, currents + 1)),
        *(f"V{number}+" for number in range(1, voltages + 1)),
    ]
    assert all(channel.quantity == "current" for channel in profile.analog_inputs[:currents])
    assert all(channel.scale == 0.01 for channel in profile.analog_inputs)
    assert profile.analog_inputs[0].maximum == 20.0
    assert profile.analog_inputs[-1].maximum == (30.0 if voltages else 20.0)


@pytest.mark.parametrize(
    ("model", "analog_type", "corrections_type", "count"),
    [
        ("N4AIA08", N4AIAAnalog08, N4AIACorrections08, 8),
        ("N4AIB16", N4AIAAnalog16, N4AIACorrections16, 16),
        ("N4AIC24", N4AIAAnalog24, N4AIACorrections24, 24),
    ],
)
def test_layout_uses_arrays(
    mock_modbus_unit, model: str, analog_type: type, corrections_type: type, count: int
) -> None:
    """Each model gets its own array; a 24-field class is not read for an 8-channel model."""
    layout = N4AIALayout(mock_modbus_unit, require_profile(model))

    analog = layout.analog_component()
    corrections = layout.corrections_component()
    assert isinstance(analog, analog_type)
    assert isinstance(corrections, corrections_type)
    assert len(analog.channels) == count
    assert len(corrections.channels) == count
    assert layout.state_component() is None
    assert isinstance(layout.settings_component(), N4AIASettings)


async def test_analog_poll_reads_one_input_block(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Eight channels are one FC04 request, and values above nominal stay values."""
    mock_modbus_unit.input.update(
        {
            0x0000: 0,
            0x0001: 100,
            0x0002: 400,
            0x0003: 1000,
            0x0004: 1500,
            0x0005: 1885,
            0x0006: 2000,
            0x0007: 2142,
        }
    )

    await device.async_update_analog()

    assert [
        (event.address, event.count, event.register_type) for event in mock_modbus_unit.read_events
    ] == [(0x0000, 8, "input")]
    assert [device.analog_input(channel) for channel in range(8)] == [
        0.0,
        1.0,
        4.0,
        10.0,
        15.0,
        18.85,
        20.0,
        21.42,
    ]


async def test_b16_and_c24_place_voltage_channels_at_the_end(
    mock_modbus_unit,
) -> None:
    """B16 puts V1+ at index 15; C24 puts V1+ and V2+ at 22 and 23."""
    b16 = EletechsupDevice(mock_modbus_unit, require_profile("N4AIB16"))
    mock_modbus_unit.input.update({0x0000: 100, 0x000F: 2500})
    await b16.async_update_analog()
    assert b16.analog_input(0) == pytest.approx(1.0)
    assert b16.analog_input(15) == pytest.approx(25.0)

    c24 = EletechsupDevice(mock_modbus_unit, require_profile("N4AIC24"))
    mock_modbus_unit.input.update({0x0016: 500, 0x0017: 1200})
    await c24.async_update_analog()
    assert c24.analog_input(22) == pytest.approx(5.0)
    assert c24.analog_input(23) == pytest.approx(12.0)


async def test_mirror_and_special_block_are_not_polled(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The ordinary poll touches FC04 only, never 0x00A0 or 0x0080."""
    await device.async_update_analog()

    assert [
        (event.address, event.count, event.register_type) for event in mock_modbus_unit.read_events
    ] == [(0x0000, 8, "input")]


@pytest.mark.parametrize(("raw", "value"), [(0, 0.0), (2142, 21.42)])
async def test_reverse_current_stays_data(
    mock_modbus_unit, device: EletechsupDevice, raw: int, value: float
) -> None:
    """Reverse current yields 0 or positive saturation, never a negative value."""
    mock_modbus_unit.input[0] = raw

    await device.async_update_analog()

    assert device.analog_input(0) == pytest.approx(value)


async def test_correction_array_is_one_block_and_device_applies_it(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The coefficient is read back; the library decodes 377 as 3.77 mA, not 4.71."""
    mock_modbus_unit.input[0] = 377
    mock_modbus_unit.holding.update({0x00C0 + offset: 1000 for offset in range(8)})

    await device.async_update_analog()
    await device.async_update_corrections()
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events[-1:]] == [
        (0x00C0, 8)
    ]
    writes = []
    mock_modbus_unit.on_write(writes.append)
    await device.async_set_correction(0, 1250)
    await device.async_set_correction(1, 800)

    assert [(event.address, event.values) for event in writes] == [
        (0x00C0, [1250]),
        (0x00C1, [800]),
    ]
    assert device.correction(0) == 1250
    assert device.correction(1) == 800
    assert device.analog_input(0) == pytest.approx(3.77)


async def test_settings_are_two_windows(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Product ID, auto report and the link live in two non-adjacent windows."""
    mock_modbus_unit.holding.update(
        {
            0x00F6: 5,
            0x00F7: 2508,
            0x00FB: 0,
            0x00FC: 2,
            0x00FD: 1,
            0x00FE: 3,
            0x00FF: 0,
        }
    )

    await device.async_update_settings()

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x00F6, 2),
        (0x00FB, 5),
    ]
    snapshot = device.settings_snapshot
    assert snapshot.product_id == 2508
    assert snapshot.auto_report_seconds == 5
    assert snapshot.relation is None
    assert snapshot.return_time_ms == 80
    assert snapshot.baudrate == 9600
    assert snapshot.parity.name == "NONE"


async def test_address_is_written_without_a_read_back(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The address applies immediately, so the old unit cannot confirm it."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    result = await device.async_write_bus_address(2)

    assert result == 2
    assert [(event.address, event.values) for event in writes] == [(0x00FD, [2])]
    assert mock_modbus_unit.read_events == []


async def test_return_time_uses_40_ms_steps(mock_modbus_unit, device: EletechsupDevice) -> None:
    """80 ms is two steps, and more than 25 steps is rejected before the bus."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_set_return_time(80)

    assert [(event.address, event.values) for event in writes] == [(0x00FC, [2])]
    writes.clear()
    with pytest.raises(ValueOutOfRangeError):
        await device.async_set_return_time(1040)
    assert writes == []


async def test_factory_reset_uses_the_address_frame(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Reset writes 0 to 0x00FB and does not read the settings back."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_factory_reset()

    assert [(event.address, event.values) for event in writes] == [(0x00FB, [0])]
    assert mock_modbus_unit.read_events == []


async def test_state_poll_sends_nothing(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A measurement-only model has no state block to read."""
    await device.async_update_state()

    assert device.state is None
    assert mock_modbus_unit.read_events == []


async def test_digital_operations_are_refused(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A measurement-only model has no output frame and no mask write."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ChannelOutOfRangeError):
        await device.async_set_digital_output(0, on=True)
    with pytest.raises(UnsupportedOperationError):
        await device.async_write_digital_outputs_mask(0)
    with pytest.raises(ChannelOutOfRangeError):
        await device.async_send_digital_output_command(0, DOControlCommand.ON)
    assert writes == []


async def test_raw_dump_contains_input_and_coefficients(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Diagnostics see FC04 words and the coefficient block, without a state block."""
    mock_modbus_unit.input[0] = 1234
    mock_modbus_unit.holding[0x00C0] = 1250

    raw = await device.async_read_raw()

    assert raw["input"][0x0000] == 1234
    assert raw["holding"][0x00C0] == 1250
    assert "state" not in raw


async def test_link_settings_write_codes(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Speed 19200 is code 4 and EVEN is code 1; the block is read back."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_write_link_settings(baudrate=19200, parity=Parity.EVEN)

    assert [(event.address, event.values) for event in writes] == [
        (0x00FE, [4]),
        (0x00FF, [1]),
    ]
    assert device.settings_snapshot.baudrate == 19200
    assert device.settings_snapshot.parity is Parity.EVEN


async def test_auto_report_write_is_explicit(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Setting the period is one explicit write; normal polling never enables it."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_set_auto_report(10)

    assert [(event.address, event.values) for event in writes] == [(0x00F6, [10])]
    assert device.settings_snapshot.auto_report_seconds == 10


async def test_layout_rejects_unknown_channel_counts(mock_modbus_unit) -> None:
    """A profile outside the three documented counts is rejected before a plan."""
    family = synthetic_family(
        key="n4aia-unknown",
        layout=N4AIALayout,
        has_service_block=False,
        has_product_id=False,
    )
    channels = tuple(
        AnalogChannel(
            key=f"c{number}",
            terminal=f"I{number}",
            quantity="current",
            unit="mA",
        )
        for number in range(1, 8)
    )
    profile = synthetic_profile(
        family=family,
        model="N4AIA99",
        digital_inputs=0,
        digital_outputs=0,
        product_ids=(),
        analog_inputs=channels,
    )
    layout = N4AIALayout(mock_modbus_unit, profile)

    with pytest.raises(ValueError, match="unsupported analog channel count"):
        layout.analog_component()
    with pytest.raises(ValueError, match="unsupported correction channel count"):
        layout.corrections_component()
    assert layout.settings_component() is None
    with pytest.raises(UnsupportedOperationError):
        await layout.write_digital_output(0, on=True)
    with pytest.raises(UnsupportedOperationError):
        await layout.write_digital_outputs_mask(0)
