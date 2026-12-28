"""The generic analog-output block: voltage setpoints and output coefficients."""

from __future__ import annotations

import pytest

from eletechsup_modbus_library import (
    AnalogOutputBlock,
    ChannelOutOfRangeError,
    EletechsupDevice,
    ValueNotStoredError,
    ValueOutOfRangeError,
    require_profile,
)

PROFILE = require_profile("N4DAC02")


@pytest.fixture
def device(mock_modbus_unit) -> EletechsupDevice:
    """Return the N4DAC02 controller bound to the mocked unit."""
    return EletechsupDevice(mock_modbus_unit, PROFILE)


def output_block(device: EletechsupDevice) -> AnalogOutputBlock:
    """Return the analog-output block declared by the N4DAC02 profile."""
    block = device.analog_outputs
    assert block is not None
    return block


def test_profile_without_outputs_has_no_block(mock_modbus_unit) -> None:
    """A family that declares no voltage outputs gets None and sends no frames."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    device = EletechsupDevice(mock_modbus_unit, require_profile("R4D7G04"))
    assert device.analog_outputs is None
    assert mock_modbus_unit.read_events == []
    assert writes == []


async def test_outputs_poll_reads_only_the_setpoint_window(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Two setpoints come in one FC03; coefficients wait for an explicit call."""
    mock_modbus_unit.holding.update({0x0000: 500, 0x0001: 1000, 0x0007: 1010, 0x0008: 990})
    block = output_block(device)

    await block.async_update()

    assert [
        (event.address, event.count, event.register_type) for event in mock_modbus_unit.read_events
    ] == [(0x0000, 2, "holding")]
    assert [channel.value for channel in block.outputs] == [5.0, 10.0]
    assert [channel.coefficient for channel in block.outputs] == [None, None]


async def test_raw_dump_includes_both_windows_without_touching_the_cache(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A diagnostics dump reads setpoints and coefficients but changes nothing."""
    mock_modbus_unit.holding.update({0x0000: 500, 0x0001: 1000, 0x0007: 1010, 0x0008: 990})
    block = output_block(device)
    calls = []
    block._outputs.add_update_listener(lambda: calls.append("outputs"))
    block._coefficients.add_update_listener(lambda: calls.append("coefficients"))

    raw = await block.async_read_raw()

    assert raw == {"holding": {0x0000: 500, 0x0001: 1000, 0x0007: 1010, 0x0008: 990}}
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [
        (0x0000, 2),
        (0x0007, 2),
    ]
    assert [channel.value for channel in block.outputs] == [None, None]
    assert [channel.coefficient for channel in block.outputs] == [None, None]
    assert calls == []


@pytest.mark.parametrize(
    ("channel", "volts", "raw"),
    [
        pytest.param(0, 0.05, 5, id="ch1-min"),
        pytest.param(0, 5.40, 540, id="ch1-max"),
        pytest.param(1, 0.10, 10, id="ch2-min"),
        pytest.param(1, 10.25, 1025, id="ch2-max"),
    ],
)
async def test_voltage_boundaries_write_one_fc06_and_verify(
    mock_modbus_unit,
    device: EletechsupDevice,
    channel: int,
    volts: float,
    raw: int,
) -> None:
    """Every accepted boundary is one FC06 followed by a confirming FC03."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await output_block(device).outputs[channel].set_voltage(volts)

    assert [(event.address, event.values, event.function_code) for event in writes] == [
        (channel, [raw], 6)
    ]
    assert output_block(device).outputs[channel].value == pytest.approx(volts)


async def test_voltage_write_touches_only_one_channel(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Writing CH1 leaves CH2's setpoint unchanged and never uses FC16."""
    mock_modbus_unit.holding.update({0x0000: 100, 0x0001: 1000})
    writes = []
    mock_modbus_unit.on_write(writes.append)
    block = output_block(device)

    await block.outputs[0].set_voltage(5.0)

    assert [(event.address, event.values, event.function_code) for event in writes] == [
        (0x0000, [500], 6)
    ]
    assert [channel.value for channel in block.outputs] == [5.0, 10.0]
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0000, 2)]


@pytest.mark.parametrize(
    ("channel", "volts", "minimum", "maximum"),
    [
        pytest.param(0, 0.04, 0.05, 5.40, id="ch1-below"),
        pytest.param(0, 5.41, 0.05, 5.40, id="ch1-above"),
        pytest.param(1, 0.09, 0.10, 10.25, id="ch2-below"),
        pytest.param(1, 10.26, 0.10, 10.25, id="ch2-above"),
    ],
)
async def test_voltage_outside_the_profile_range_sends_no_frame(  # noqa: PLR0913, PLR0917
    mock_modbus_unit,
    device: EletechsupDevice,
    channel: int,
    volts: float,
    minimum: float,
    maximum: float,
) -> None:
    """Bounds are the tested register limits, not the nominal documentation range."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueOutOfRangeError) as error:
        await output_block(device).outputs[channel].set_voltage(volts)

    assert (error.value.value, error.value.minimum, error.value.maximum) == (
        volts,
        minimum,
        maximum,
    )
    assert writes == []


@pytest.mark.parametrize("volts", [pytest.param(0.055, id="low"), pytest.param(5.005, id="high")])
async def test_voltage_must_be_a_multiple_of_the_scale(
    mock_modbus_unit, device: EletechsupDevice, volts: float
) -> None:
    """The library refuses an off-scale value instead of silently rounding it."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueError, match="multiple of the channel scale"):
        await output_block(device).outputs[0].set_voltage(volts)

    assert writes == []


@pytest.mark.parametrize(
    "volts",
    [
        pytest.param(True, id="bool"),
        pytest.param("5.0", id="string"),
        pytest.param(float("inf"), id="infinity"),
        pytest.param(float("nan"), id="nan"),
    ],
)
async def test_voltage_must_be_a_finite_number(
    mock_modbus_unit, device: EletechsupDevice, volts: object
) -> None:
    """Wrong Python types and non-finite numbers never become a setpoint frame."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueError, match="finite voltage"):
        await output_block(device).outputs[0].set_voltage(volts)  # type: ignore[arg-type]

    assert writes == []


async def test_voltage_indices_outside_the_block_send_no_frame(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The block-level write accepts only the two declared channel numbers."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    block = output_block(device)

    with pytest.raises(ChannelOutOfRangeError):
        await block.write_voltage(2, 1.0)
    with pytest.raises(ChannelOutOfRangeError):
        await block.write_coefficient(2, 1000)
    with pytest.raises(IndexError):
        _ = block.outputs[2]
    assert writes == []


async def test_a_changed_setpoint_word_is_not_stored(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A read-back of another word raises with both raw values."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 0

    mock_modbus_unit.on_write(keep_old)

    with pytest.raises(ValueNotStoredError) as error:
        await output_block(device).outputs[0].set_voltage(5.0)

    assert (error.value.requested, error.value.stored) == (500, 0)


async def test_coefficients_are_read_on_request_only(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """One FC03 on 0x0007 reads both coefficients and leaves setpoints unpolled."""
    mock_modbus_unit.holding.update({0x0007: 1010, 0x0008: 990})
    block = output_block(device)

    await block.async_update_coefficients()

    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0007, 2)]
    assert [channel.coefficient for channel in block.outputs] == [1010, 990]
    assert [channel.value for channel in block.outputs] == [None, None]


@pytest.mark.parametrize(
    "value", [pytest.param(0, id="zero"), pytest.param(1, id="one"), pytest.param(65535, id="max")]
)
async def test_every_word_coefficient_is_accepted(
    mock_modbus_unit, device: EletechsupDevice, value: int
) -> None:
    """All 16-bit values are stored as words, including the saturating extremes."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await output_block(device).outputs[0].set_coefficient(value)

    assert [(event.address, event.values, event.function_code) for event in writes] == [
        (0x0007, [value], 6)
    ]
    assert output_block(device).outputs[0].coefficient == value


async def test_coefficient_write_keeps_the_setpoint_cache(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Coefficient write uses one FC06 and one FC03 and never touches the setpoint cache."""
    mock_modbus_unit.holding.update({0x0000: 500, 0x0001: 1000, 0x0007: 1000, 0x0008: 1000})
    block = output_block(device)
    await block.async_update()
    await block.async_update_coefficients()
    mock_modbus_unit.read_events.clear()
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await block.outputs[1].set_coefficient(2000)

    assert [(event.address, event.values, event.function_code) for event in writes] == [
        (0x0008, [2000], 6)
    ]
    assert [(event.address, event.count) for event in mock_modbus_unit.read_events] == [(0x0007, 2)]
    assert [channel.coefficient for channel in block.outputs] == [1000, 2000]
    assert [channel.value for channel in block.outputs] == [5.0, 10.0]


@pytest.mark.parametrize("value", [pytest.param(-1, id="below"), pytest.param(65536, id="above")])
async def test_coefficient_outside_the_word_range_sends_no_frame(
    mock_modbus_unit, device: EletechsupDevice, value: int
) -> None:
    """The coefficient is a 16-bit word and nothing broader is written."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueOutOfRangeError):
        await output_block(device).outputs[0].set_coefficient(value)

    assert writes == []


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(True, id="bool"),
        pytest.param(1000.0, id="float"),
        pytest.param("1000", id="string"),
    ],
)
async def test_coefficient_must_be_an_integer_word(
    mock_modbus_unit, device: EletechsupDevice, value: object
) -> None:
    """A non-integer coefficient is malformed Python input, not a register value."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueError, match="integer output coefficient"):
        await output_block(device).outputs[0].set_coefficient(value)  # type: ignore[arg-type]

    assert writes == []


async def test_a_changed_coefficient_word_is_not_stored(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A mismatch on the coefficient read-back reports both raw words."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[event.address] = 1000

    mock_modbus_unit.holding[0x0007] = 1000
    mock_modbus_unit.on_write(keep_old)

    with pytest.raises(ValueNotStoredError) as error:
        await output_block(device).outputs[0].set_coefficient(2000)

    assert (error.value.requested, error.value.stored) == (2000, 1000)
