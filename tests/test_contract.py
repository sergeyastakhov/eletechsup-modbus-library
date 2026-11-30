"""Contract details found by the verification pass: bounds, errors, dumps, variants."""

from __future__ import annotations

import pytest
from modbus_connection import ModbusExceptionError, ModbusTimeoutError
from support import synthetic_family, synthetic_profile

from eletechsup_modbus_library import (
    ChannelOutOfRangeError,
    EletechsupDevice,
    Layout,
    Parity,
    RelationMode,
    UnknownFamilyError,
    UnknownLayoutError,
    UnknownVariantError,
    UnsupportedOperationError,
    UnsupportedValueError,
    ValueNotStoredError,
    ValueOutOfRangeError,
    build_registry,
    profile_for_model,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)

PROFILE = require_profile("10IOA04")


class _CustomLayout(Layout):
    """A layout a library user could write; it reads nothing."""

    def __init__(self, unit, profile, variant=None) -> None:
        super().__init__(unit, profile, variant)
        self.built = True

    def state_component(self):
        """No state."""
        return

    def settings_component(self):
        """No settings."""
        return

    async def write_digital_output(self, channel: int, *, on: bool) -> None:
        """Nothing to write."""
        raise NotImplementedError

    async def write_digital_outputs_mask(self, mask: int) -> None:
        """Nothing to write."""
        raise NotImplementedError


@pytest.fixture
def device(mock_modbus_unit) -> EletechsupDevice:
    """Return a controller bound to the mocked unit."""
    return EletechsupDevice(mock_modbus_unit, PROFILE)


async def test_relation_out_of_range_sends_no_frames(
    device: EletechsupDevice, mock_modbus_unit
) -> None:
    """A mode outside the documented set fails before the bus."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    with pytest.raises(ValueOutOfRangeError):
        await device.async_set_relation(9)  # type: ignore[arg-type]
    assert writes == []


async def test_relation_boundary_is_accepted(mock_modbus_unit) -> None:
    """The last documented mode is writable on a twelve-channel model."""
    device = EletechsupDevice(mock_modbus_unit, require_profile("10IOA12"))
    await device.async_set_relation(RelationMode.OUTPUT_FOLLOWS_INPUT)
    assert mock_modbus_unit.holding[0x00FA] == 5


async def test_settings_read_back_failure_stays_a_transport_error(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A failed verification read is reported as a link problem, not as "not stored"."""
    mock_modbus_unit.fail_read(0x00F7, ModbusExceptionError.from_code(2, "illegal address"))

    with pytest.raises(ModbusExceptionError):
        await device.async_set_relation(RelationMode.INTERLOCKING)


async def test_modbus_exception_passes_through(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A device-level exception stays a transport error, not a library one."""
    mock_modbus_unit.fail_read(0x0090, ModbusExceptionError.from_code(2, "illegal address"))
    with pytest.raises(ModbusExceptionError):
        await device.async_update_state()


async def test_error_attributes_describe_the_problem(device: EletechsupDevice) -> None:
    """Errors carry the values a caller needs to build a message."""
    with pytest.raises(ChannelOutOfRangeError) as channel:
        device.digital_output(4)
    assert (channel.value.channel, channel.value.limit) == (4, 4)

    with pytest.raises(ValueOutOfRangeError) as value:
        await device.async_set_auto_report(256)
    assert (value.value.field, value.value.value) == ("auto report", 256)
    assert (value.value.minimum, value.value.maximum) == (0, 255)


def test_knowledge_errors_carry_their_key() -> None:
    """Registry errors name the family, the model and the layout."""
    with pytest.raises(UnknownFamilyError) as family:
        profiles_for_family("no-such-family")
    assert family.value.family == "no-such-family"

    with pytest.raises(UnknownLayoutError) as layout:
        synthetic_profile(family=synthetic_family(layout=str))
    assert layout.value.layout is str


async def test_state_is_read_from_holding_registers(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Masks come from holding registers, not from coils or discrete inputs."""
    await device.async_update_state()
    assert [event.register_type for event in mock_modbus_unit.read_events] == [
        "holding",
        "holding",
    ]


async def test_output_write_keeps_neighbours(mock_modbus_unit, device: EletechsupDevice) -> None:
    """Switching one relay does not touch the others."""
    mock_modbus_unit.coil[0] = True
    mock_modbus_unit.coil[1] = False
    mock_modbus_unit.coil[2] = True

    await device.async_set_digital_output(1, on=True)

    assert mock_modbus_unit.coil[0] is True
    assert mock_modbus_unit.coil[1] is True
    assert mock_modbus_unit.coil[2] is True


async def test_mask_write_is_confirmed_by_reading(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """The mask write is followed by a state read."""
    await device.async_write_digital_outputs_mask(0b0101)

    assert mock_modbus_unit.holding[0x0080] == 0b0101
    assert [event.address for event in mock_modbus_unit.read_events] == [0x0080, 0x0090]


async def test_mask_write_reports_ignored_write(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A device that keeps the old mask is reported."""

    def keep_old(event) -> None:
        mock_modbus_unit.holding[0x0080] = 0

    mock_modbus_unit.on_write(keep_old)
    with pytest.raises(ValueNotStoredError) as error:
        await device.async_write_digital_outputs_mask(0b0101)
    assert error.value.field == "outputs mask"
    assert error.value.stored == 0


async def test_dump_does_not_replace_cached_values(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A diagnostics dump reads registers without touching the shown values."""
    mock_modbus_unit.holding[0x0080] = 5
    await device.async_update_state()

    mock_modbus_unit.holding[0x0080] = 7
    raw = await device.async_read_raw()

    assert raw["holding"][0x0080] == 7
    assert device.digital_outputs_mask == 5


async def test_dump_propagates_transport_errors(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A silent device fails the dump instead of returning partial data."""
    mock_modbus_unit.fail_read(0x0080, ModbusTimeoutError("timeout"))
    with pytest.raises(ModbusTimeoutError):
        await device.async_read_raw()


async def test_link_settings_write_only_baudrate(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """Passing one value writes one register and leaves parity alone."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_write_link_settings(baudrate=19200)

    assert [(event.address, event.values) for event in writes] == [(0x00FE, [4])]
    assert mock_modbus_unit.holding.get(0x00FF, 0) == 0


async def test_unsupported_baudrate_lists_the_options(device: EletechsupDevice) -> None:
    """A baud rate the protocol does not have reports the supported set."""
    with pytest.raises(UnsupportedValueError) as error:
        await device.async_write_link_settings(baudrate=12345)
    assert 19200 in error.value.supported
    assert "19200" in str(error.value)


async def test_factory_reset_passes_transport_errors(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """A failed reset write is reported, not swallowed."""
    mock_modbus_unit.fail_write(0x00FB, ModbusTimeoutError("timeout"))
    with pytest.raises(ModbusTimeoutError):
        await device.async_factory_reset()


async def test_variant_reaches_the_layout(mock_modbus_unit) -> None:
    """The layout receives the hardware variant, because the variant changes addresses."""
    profile = synthetic_profile(variants=("m0_open", "m0_shorted"))
    device = EletechsupDevice(mock_modbus_unit, profile, variant="m0_shorted")
    assert device.profile is profile
    assert device.variant == "m0_shorted"
    assert device.layout.variant == "m0_shorted"


async def test_missing_variant_fails_before_the_bus(mock_modbus_unit) -> None:
    """A family with variants refuses to start without a choice."""
    profile = synthetic_profile(variants=("m0_open",))
    with pytest.raises(UnknownVariantError):
        EletechsupDevice(mock_modbus_unit, profile)
    assert mock_modbus_unit.read_events == []


async def test_custom_layout_is_a_supported_extension(mock_modbus_unit) -> None:
    """A layout written outside the library is accepted and used as is."""
    device = EletechsupDevice(
        mock_modbus_unit, synthetic_profile(family=synthetic_family(layout=_CustomLayout))
    )

    assert isinstance(device.layout, _CustomLayout)
    assert device.layout.built is True
    await device.async_update_state()
    assert mock_modbus_unit.read_events == []


def test_product_id_lookup_handles_the_second_collision() -> None:
    """2516 is used by two families, so lookup stays inside the requested one."""
    registry = build_registry(
        [
            synthetic_profile(
                family=synthetic_family(key="25io"),
                model="25IOB16",
                digital_inputs=16,
                digital_outputs=16,
                product_ids=(2516,),
            ),
            synthetic_profile(
                family=synthetic_family(key="n4aia", layout=_CustomLayout),
                model="N4AIB16",
                digital_inputs=0,
                digital_outputs=0,
                product_ids=(2516,),
            ),
        ]
    )
    assert profile_for_product_id("25io", 2516, registry).model == "25IOB16"
    assert profile_for_product_id("n4aia", 2516, registry).model == "N4AIB16"


async def test_unknown_codes_stay_visible_in_the_dump(
    mock_modbus_unit, device: EletechsupDevice
) -> None:
    """An unknown code decodes to ``None`` and keeps its raw value in the dump."""
    mock_modbus_unit.holding[0x00FA] = 7
    mock_modbus_unit.holding[0x00FF] = 5

    await device.async_update_settings()
    raw = await device.async_read_raw()

    assert device.relation is None
    assert device.parity is None
    assert raw["holding"][0x00FA] == 7
    assert raw["holding"][0x00FF] == 5


@pytest.mark.parametrize(("code", "rate"), [(3, 9600), (4, 19200)])
async def test_known_baudrate_codes(
    mock_modbus_unit, device: EletechsupDevice, code: int, rate: int
) -> None:
    """A known speed code decodes to bit/s."""
    mock_modbus_unit.holding[0x00FE] = code
    await device.async_update_settings()
    assert device.baudrate == rate


async def test_reordered_parity_map_handles_odd(mock_modbus_unit) -> None:
    """With a reordered map the ODD parity uses the code the family declares."""
    device = EletechsupDevice(
        mock_modbus_unit,
        synthetic_profile(family=synthetic_family(parity_codes={"N": 2, "O": 1, "E": 0})),
    )
    await device.async_write_link_settings(parity=Parity.ODD)
    assert mock_modbus_unit.holding[0x00FF] == 1
    assert device.parity is Parity.ODD


@pytest.mark.parametrize("model", ["10IOA01", "10IOA02", "10IOA04", "10IOA08", "10IOA12"])
def test_link_properties_are_declared(model: str) -> None:
    """The integration reads these two flags to build its bus dialog."""
    profile = profile_for_model(model)
    assert profile is not None
    assert profile.family.address_writable is False
    assert profile.family.bus_settings_need_power_cycle is True


async def test_settings_absent_is_a_library_error(mock_modbus_unit) -> None:
    """A family without the settings block refuses settings operations by type."""
    device = EletechsupDevice(
        mock_modbus_unit, synthetic_profile(family=synthetic_family(has_service_block=False))
    )
    for operation in (
        device.async_set_relation(RelationMode.MOMENTARY),
        device.async_write_link_settings(parity=Parity.EVEN),
        device.async_factory_reset(),
    ):
        with pytest.raises(UnsupportedOperationError):
            await operation


async def test_inputs_use_their_own_bound(mock_modbus_unit) -> None:
    """A model with more outputs than inputs rejects the input by the input count."""
    device = EletechsupDevice(
        mock_modbus_unit, synthetic_profile(digital_inputs=2, digital_outputs=4)
    )

    assert device.digital_input(1) is None
    with pytest.raises(ChannelOutOfRangeError) as error:
        device.digital_input(2)
    assert (error.value.channel, error.value.limit) == (2, 2)

    assert device.digital_output(3) is None


async def test_settings_writes_use_fc06(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A settings write is a single-register write, not a mask or coil write."""
    writes = []
    mock_modbus_unit.on_write(writes.append)

    await device.async_set_auto_report(10)

    assert writes
    assert writes[0].function_code == 0x06
    assert writes[0].register_type == "holding"


async def test_dump_does_not_notify_listeners(mock_modbus_unit, device: EletechsupDevice) -> None:
    """A diagnostics dump must not wake the listeners that drive the entities."""
    calls = []
    device.state.add_update_listener(lambda: calls.append(True))

    await device.async_read_raw()

    assert calls == []


@pytest.mark.parametrize(
    ("method", "value", "address"),
    [
        ("async_set_auto_report", 0, 0x00F8),
        ("async_set_auto_report", 255, 0x00F8),
        ("async_set_return_time", 0, 0x00FC),
        ("async_set_return_time", 255, 0x00FC),
    ],
)
async def test_range_boundaries_are_accepted(
    mock_modbus_unit, device: EletechsupDevice, method: str, value: int, address: int
) -> None:
    """Both ends of every documented range are writable."""
    await getattr(device, method)(value)
    assert mock_modbus_unit.holding[address] == value


async def test_a_family_with_switches_refuses_the_address_write(mock_modbus_unit) -> None:
    """The DIP-switch family has no writable address, so no frame is sent."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    device = EletechsupDevice(mock_modbus_unit, PROFILE)

    with pytest.raises(UnsupportedOperationError) as error:
        await device.async_write_bus_address(5)

    assert error.value.operation == "bus address write"
    assert error.value.model == PROFILE.model
    assert PROFILE.family.address_writable is False
    assert writes == []


async def test_a_writable_address_is_written_within_the_family_range(
    mock_modbus_unit,
) -> None:
    """A family that writes the address accepts the far end of its own range."""
    device = EletechsupDevice(
        mock_modbus_unit,
        synthetic_profile(
            family=synthetic_family(min_address=1, max_address=247, address_writable=True)
        ),
    )

    await device.async_write_bus_address(200)

    assert mock_modbus_unit.holding[0x00FD] == 200


@pytest.mark.parametrize("address", [0, 248])
async def test_an_address_outside_the_family_range_is_refused(
    mock_modbus_unit, address: int
) -> None:
    """The family range, not the byte, decides what is written."""
    writes = []
    mock_modbus_unit.on_write(writes.append)
    device = EletechsupDevice(
        mock_modbus_unit,
        synthetic_profile(
            family=synthetic_family(min_address=1, max_address=247, address_writable=True)
        ),
    )

    with pytest.raises(ValueOutOfRangeError):
        await device.async_write_bus_address(address)

    assert writes == []


async def test_dump_skips_a_family_without_the_settings_block(mock_modbus_unit) -> None:
    """A family without the service block dumps only what it has."""
    device = EletechsupDevice(
        mock_modbus_unit, synthetic_profile(family=synthetic_family(has_service_block=False))
    )

    raw = await device.async_read_raw()

    assert set(raw) == {"holding"}
    assert [event.address for event in mock_modbus_unit.read_events] == [0x0080, 0x0090]


@pytest.mark.parametrize(("mask", "written"), [(0, 0x0000), (15, 0x000F)])
async def test_mask_boundaries_are_accepted(
    mock_modbus_unit, device: EletechsupDevice, mask: int, written: int
) -> None:
    """The empty mask and the full mask are both valid."""
    await device.async_write_digital_outputs_mask(mask)
    assert mock_modbus_unit.holding[0x0080] == written
