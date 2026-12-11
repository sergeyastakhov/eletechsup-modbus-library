"""The device object: one Modbus unit over a family register map."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Protocol, runtime_checkable

from modbus_connection.model import Device

from .commands import DOControlCommand
from .const import (
    BAUDRATE_CODES,
    FACTORY_RESET_VALUE,
    HOLDING_FACTORY_RESET,
    MAX_AUTO_REPORT_SECONDS,
    Parity,
    RelationMode,
    ResetStyle,
)
from .errors import (
    ChannelOutOfRangeError,
    ResetUnitRequiredError,
    UnsupportedOperationError,
    UnsupportedValueError,
    ValueNotStoredError,
    ValueOutOfRangeError,
)
from .profiles import DeviceProfile, ensure_variant

if TYPE_CHECKING:
    from collections.abc import Iterable

    from modbus_connection import ModbusUnit
    from modbus_connection.model import Component, Raw, UpdateReport

    from .profiles import AnalogChannel

__all__ = ["EletechsupDevice", "SettingsSnapshot"]

_PARITY_BY_NAME: Final[dict[str, Parity]] = {
    "N": Parity.NONE,
    "O": Parity.ODD,
    "E": Parity.EVEN,
}
_PARITY_NAME_BY_VALUE: Final[dict[Parity, str]] = {
    parity: name for name, parity in _PARITY_BY_NAME.items()
}


@runtime_checkable
class _IndexedChannelReader(Protocol):
    """A component that exposes its channels as an indexable array."""

    def channel_value(self, channel: int) -> int | None: ...


@runtime_checkable
class _IndexedCorrectionAccess(Protocol):
    """A component that exposes indexed correction reads and writes."""

    def correction_value(self, channel: int) -> int | None: ...

    async def write_channel(self, channel: int, value: int) -> None: ...


def _analog_word(component: object, channel: int, key: str) -> int | None:
    """Read an analog channel by index, or by its legacy field name."""
    if isinstance(component, _IndexedChannelReader):
        return _as_int(component.channel_value(channel))
    return _as_int(getattr(component, key, None))


def _correction_word(component: object, channel: int, key: str) -> int | None:
    """Read a correction by index, or by its legacy field name."""
    if isinstance(component, _IndexedCorrectionAccess):
        return _as_int(component.correction_value(channel))
    return _as_int(getattr(component, key, None))


@dataclass(frozen=True, slots=True)
class SettingsSnapshot:
    """Decoded settings block, with ``None`` for a value the device does not report."""

    product_id: int | None
    auto_report_seconds: int | None
    relation: RelationMode | None
    return_time_ms: int | None
    address: int | None
    baudrate: int | None
    parity: Parity | None
    auto_report_ai_seconds: int | None = None
    auto_report_di_seconds: int | None = None


class EletechsupDevice(Device):
    """A single Eletechsup module on the bus.

    The object never opens a connection: it runs on the Modbus unit it is
    given, so the transport stays with the caller. It also carries no register
    addresses of its own: the layout it is given decides which components exist
    and how an output is written.

    Signal accessors name the signal kind (``digital_output``,
    ``digital_input``, ``analog_input``) instead of a bare ``output``/``input``:
    the same family grows analog channels, and a generic name would then read as
    if every channel were a bit.
    """

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        *,
        variant: str | None = None,
    ) -> None:
        """Bind the object to a unit and a profile."""
        super().__init__(unit)
        self._profile = profile
        self._variant = ensure_variant(profile, variant)
        self.layout = profile.family.layout(unit, profile, self._variant)
        self.state = self.layout.state_component()
        self.settings = self.layout.settings_component()
        self.analog = self.layout.analog_component()
        self.corrections = self.layout.corrections_component()

    @property
    def profile(self) -> DeviceProfile:
        """The model profile this object serves."""
        return self._profile

    @property
    def variant(self) -> str | None:
        """The hardware variant in use, if the family has any."""
        return self._variant

    @property
    def analog_channels(self) -> tuple[AnalogChannel, ...]:
        """The analog channels the profile declares, in register order."""
        return self._profile.analog_inputs

    async def async_update_state(self) -> None:
        """Read both masks.

        A read that the device refused is raised instead of being left in the
        poll report: after this call the state is either current or the caller
        gets the transport error unmodified.
        """
        _raise_failed(await self.async_poll(("state",)))

    async def async_update_settings(self) -> None:
        """Read the settings block in one request.

        Verification of a settings write reads the whole block rather than the
        single register: the block is one request either way, and it leaves the
        snapshot consistent with the device. A read the device refused is
        raised, so a failed verification never turns into "not stored".
        """
        _raise_failed(await self.async_poll(("settings",)))

    async def async_update_analog(self) -> None:
        """Read the analog inputs in one request."""
        if self.analog is None:
            raise UnsupportedOperationError(self._profile.model, "analog inputs")
        _raise_failed(await self.async_poll(("analog",)))

    async def async_update_corrections(self) -> None:
        """Read the analog correction coefficients in one request."""
        if self.corrections is None:
            raise UnsupportedOperationError(self._profile.model, "analog corrections")
        _raise_failed(await self.async_poll(("corrections",)))

    @property
    def digital_outputs_mask(self) -> int | None:
        """The relay (or field-effect) output mask as last read.

        A model with more than 16 outputs keeps the high half in a second
        register; the property joins both words so the caller always sees one
        mask whose bit N is channel N.
        """
        low = _as_int(getattr(self.state, "outputs", None))
        if low is None:
            return None
        high = _as_int(getattr(self.state, "outputs_hi", None))
        return low if high is None else low | high << 16

    @property
    def digital_inputs_mask(self) -> int | None:
        """The discrete input mask as last read."""
        return _as_int(getattr(self.state, "inputs", None))

    def digital_output(self, channel: int) -> bool | None:
        """Return the last known state of one digital output."""
        self._check_output(channel)
        mask = self.digital_outputs_mask
        return None if mask is None else bool(mask >> channel & 1)

    def digital_input(self, channel: int) -> bool | None:
        """Return the last known state of one discrete input."""
        self._check_input(channel)
        mask = self.digital_inputs_mask
        return None if mask is None else bool(mask >> channel & 1)

    def analog_input(self, channel: int) -> float | None:
        """Return the last known value of one analog channel, in its unit."""
        self._check_analog(channel)
        spec = self._profile.analog_inputs[channel]
        raw = None if self.analog is None else _analog_word(self.analog, channel, spec.key)
        setting = (
            None
            if spec.scale_setting is None
            else _as_int(_field(self.settings, spec.scale_setting))
        )
        return None if raw is None else spec.decode(raw, setting=setting)

    def correction(self, channel: int) -> int | None:
        """Return the last known correction of one analog channel."""
        self._check_analog(channel)
        spec = self._profile.analog_inputs[channel]
        key = spec.correction_key or spec.key
        if self.corrections is None:
            return None
        return _correction_word(self.corrections, channel, key)

    @property
    def relation(self) -> RelationMode | None:
        """The decoded relation mode, or ``None`` for an unknown code."""
        code = _as_int(_field(self.settings, "relation"))
        if code is None:
            return None
        return RelationMode(code) if code in RelationMode._value2member_map_ else None

    @property
    def baudrate(self) -> int | None:
        """The configured baud rate in bit/s, or ``None`` when the family does not declare it."""
        code = _as_int(_field(self.settings, "baudrate_code"))
        reverse = {value: rate for rate, value in self._baudrate_codes.items()}
        rate = None if code is None else reverse.get(code)
        return rate if rate in self._profile.family.baudrates else None

    @property
    def parity(self) -> Parity | None:
        """The configured parity, or ``None`` for an unknown code."""
        code = _as_int(_field(self.settings, "parity_code"))
        if code is None:
            return None
        name = self._parity_names.get(code)
        return _PARITY_BY_NAME.get(name) if name is not None else None

    @property
    def settings_snapshot(self) -> SettingsSnapshot:
        """Return the decoded settings block."""
        raw_time = _as_int(_field(self.settings, "return_time"))
        return SettingsSnapshot(
            product_id=_as_int(_field(self.settings, "product_id")),
            auto_report_seconds=_as_int(_field(self.settings, "auto_report")),
            relation=self.relation,
            return_time_ms=(
                None if raw_time is None else raw_time * self._profile.family.bus_delay_step_ms
            ),
            address=_as_int(_field(self.settings, "address")),
            baudrate=self.baudrate,
            parity=self.parity,
            auto_report_ai_seconds=_as_int(_field(self.settings, "auto_report_ai")),
            auto_report_di_seconds=_as_int(_field(self.settings, "auto_report_di")),
        )

    async def async_read_raw(self, names: Iterable[str] | None = None) -> Raw:
        """Read raw registers of the named sub-systems, defaulting to all of them.

        The registers are read straight from the unit, not through the
        components, so a dump taken for diagnostics does not replace the values
        the entities are showing and does not notify listeners.
        """
        await self.async_ensure_setup()
        raw: Raw = {}
        for name in names or ("state", "settings", "analog", "corrections"):
            component = getattr(self, name)
            if component is None:
                continue
            space = component.register_space
            reader = (
                self.modbus_unit.read_input_registers
                if space == "input"
                else self.modbus_unit.read_holding_registers
            )
            values_by_address = raw.setdefault(space, {})
            for start, end in component.register_ranges:
                values = await reader(start, end - start + 1)
                for offset, value in enumerate(values):
                    values_by_address[start + offset] = value
        return raw

    async def async_set_digital_output(self, channel: int, *, on: bool) -> None:
        """Switch one digital output with a single-coil write.

        A coil write touches only its channel, so it cannot revert a relay
        switched by somebody else between two polls. The channel count comes
        from the profile, so models with more channels need no new code.
        """
        self._check_output(channel)
        await self.layout.write_digital_output(channel, on=on)

    async def async_send_digital_output_command(
        self,
        channel: int,
        command: DOControlCommand,
        *,
        delay_seconds: int | None = None,
    ) -> None:
        """Send a family-independent command to a digital output.

        The layout maps ``DOControlCommand`` to the family's own code, so this
        method stays the same for RYR and the command-based families that
        follow. ``ALL_ON`` and ``ALL_OFF`` are documented for channel 1
        (one-based; register 0 here) but affect all outputs; they are written
        to the channel passed here, so the caller decides which register
        carries them. A family that does not offer the command refuses it
        before a frame. Commands that change state asynchronously -- momentary,
        interlock and delay -- are not verified by a read; the next state poll
        shows the result.
        """
        self._check_do_command(command)
        self._check_output(channel)
        await self.layout.send_digital_output_command(channel, command, delay_seconds=delay_seconds)

    async def async_write_digital_outputs_mask(self, mask: int) -> None:
        """Write the whole output mask in one register write and verify it.

        This overwrites every channel at once, so an output switched by
        somebody else between the last poll and this call is silently
        reverted. Prefer ``async_set_digital_output`` unless the whole mask is
        meant to change.
        """
        maximum = (1 << self._profile.digital_outputs) - 1
        if not 0 <= mask <= maximum:
            raise ValueOutOfRangeError("outputs mask", mask, 0, maximum)
        await self.layout.write_digital_outputs_mask(mask)
        await self.async_update_state()
        stored = self.digital_outputs_mask
        if stored != mask:
            raise ValueNotStoredError("outputs mask", mask, stored)

    async def async_set_relation(self, mode: RelationMode) -> None:
        """Set the relation between inputs and outputs and verify it."""
        if mode not in RelationMode._value2member_map_:
            raise ValueOutOfRangeError("relation", int(mode), 0, 5)
        await self._write_settings("relation", int(mode))

    async def async_set_auto_report(self, seconds: int) -> None:
        """Set the single auto-report period and verify it.

        Families with separate analog and discrete periods use
        ``async_set_auto_report_ai`` and ``async_set_auto_report_di`` instead;
        this method refuses them by type.
        """
        self._check_value("auto report", seconds, 0, MAX_AUTO_REPORT_SECONDS)
        await self._write_settings("auto_report", seconds)

    async def async_set_auto_report_ai(self, seconds: int) -> None:
        """Set the analog auto-report period and verify it."""
        self._check_value("analog auto report", seconds, 0, MAX_AUTO_REPORT_SECONDS)
        await self._write_settings("auto_report_ai", seconds, operation="analog auto report")

    async def async_set_auto_report_di(self, seconds: int) -> None:
        """Set the discrete-input auto-report period and verify it."""
        self._check_value("discrete auto report", seconds, 0, MAX_AUTO_REPORT_SECONDS)
        await self._write_settings("auto_report_di", seconds, operation="discrete auto report")

    async def async_set_correction(self, channel: int, value: int) -> None:
        """Write one analog correction and verify it only when the family can."""
        corrections = self._require_corrections("analog correction")
        self._check_analog(channel)
        self._check_value("correction", value, 0, 0xFFFF)
        spec = self._profile.analog_inputs[channel]
        key = spec.correction_key or spec.key
        writer = corrections if isinstance(corrections, _IndexedCorrectionAccess) else None
        if writer is not None:
            await writer.write_channel(channel, value)
        else:
            await corrections.write(key, value)
        if not self._profile.family.correction_readback:
            return
        await self.async_update_corrections()
        stored = _correction_word(corrections, channel, key)
        if stored != value:
            label = f"correction {key}"
            raise ValueNotStoredError(label, value, stored)

    async def async_set_return_time(self, milliseconds: int) -> None:
        """Set the answer delay and verify it.

        The register counts steps of the family (1 ms or 40 ms), so the delay
        must be a multiple of the profile's step.
        """
        units = self._units_for_ms("return time", milliseconds)
        await self._write_settings("return_time", units)

    async def async_write_bus_address(self, address: int) -> int:
        """Write the bus address and return it.

        A family whose address is set by switches does not accept the write at
        all, so the call is refused before a frame. A family whose address
        applies immediately cannot be verified through the same unit: the device
        already answers on the new address, so the caller must rebuild the unit.
        """
        family = self._profile.family
        if not family.address_writable:
            raise UnsupportedOperationError(self._profile.model, "bus address write")
        self._check_value("bus address", address, family.min_address, family.max_address)
        if family.address_applies_immediately:
            settings = self._require_settings("bus address write")
            await settings.write("address", address)
            return address
        await self._write_settings("address", address, label="bus_address")
        return address

    async def async_write_link_settings(
        self,
        *,
        baudrate: int | None = None,
        parity: Parity | None = None,
    ) -> None:
        """Write baud rate and parity, then verify both.

        The device keeps answering with the old parameters until it is power
        cycled, so the read-back right after the write is the only check. Both
        values are compared as register codes: that is what the device stores,
        and the codes differ between families. A family whose speed is set by
        switches refuses the speed write before any frame; parity still works.
        """
        if baudrate is not None and not self._profile.family.baudrate_writable:
            raise UnsupportedOperationError(self._profile.model, "baudrate write")
        settings = self._require_settings("link settings")
        if baudrate is None and parity is None:
            message = "nothing to write: pass baudrate, parity or both"
            raise ValueError(message)
        baud_code = None
        if baudrate is not None:
            if baudrate not in self._profile.family.baudrates:
                raise UnsupportedValueError("baudrate", baudrate, self._profile.family.baudrates)
            baud_code = self._baudrate_codes.get(baudrate)
            if baud_code is None:
                raise UnsupportedValueError("baudrate", baudrate, self._profile.family.baudrates)
        parity_code = self._parity_code(parity)
        if baud_code is not None:
            await settings.write("baudrate_code", baud_code)
        if parity_code is not None:
            await settings.write("parity_code", parity_code)
        await self.async_update_settings()
        stored_baud = _as_int(getattr(settings, "baudrate_code", None))
        if baud_code is not None and stored_baud != baud_code:
            raise ValueNotStoredError("baudrate code", baud_code, stored_baud)
        stored_parity = _as_int(getattr(settings, "parity_code", None))
        if parity_code is not None and stored_parity != parity_code:
            raise ValueNotStoredError("parity code", parity_code, stored_parity)

    async def async_factory_reset(self, *, reset_unit: ModbusUnit | None = None) -> None:
        """Reset the device to factory defaults.

        The reset is written once and not verified: after it the device changes
        speed, parity, address and return time, so a read-back would fail for
        reasons that are not an error.

        A family may document the reset frame as targeting a special unit id
        instead of the device address (R4D7G04 documents 0xFF, which is not the
        standard Modbus broadcast 0). Such a family declares ``reset_unit_id``;
        the caller passes a unit bound to that address for this one call, for
        example a temporary unit the integration creates on demand.
        """
        if self._profile.family.reset_style is ResetStyle.NONE:
            raise UnsupportedOperationError(self._profile.model, "factory reset")
        if self._profile.family.reset_style is ResetStyle.SPEED_CODE:
            settings = self._require_settings("factory reset")
            code = self._profile.family.reset_code
            if code is None:
                raise UnsupportedOperationError(self._profile.model, "factory reset")
            await settings.write("baudrate_code", code)
            return
        if self._profile.family.reset_unit_id is None:
            settings = self._require_settings("factory reset")
            await settings.write("factory_reset", FACTORY_RESET_VALUE)
            return
        if reset_unit is None:
            unit_id = self._profile.family.reset_unit_id
            raise ResetUnitRequiredError(self._profile.model, unit_id)
        await reset_unit.write_register(HOLDING_FACTORY_RESET, FACTORY_RESET_VALUE)

    async def _write_settings(
        self,
        field: str,
        value: int,
        *,
        label: str | None = None,
        operation: str | None = None,
    ) -> None:
        """Write a settings field, then read the block back and compare."""
        settings = self._require_field(field, operation or field)
        await settings.write(field, value)
        await self.async_update_settings()
        stored = _as_int(getattr(settings, field, None))
        if stored != value:
            raise ValueNotStoredError(label or field, value, stored)

    def _require_settings(self, operation: str) -> Component:
        """Return the settings component, or refuse an operation the model lacks."""
        if self.settings is None:
            raise UnsupportedOperationError(self._profile.model, operation)
        return self.settings

    def _require_field(self, field: str, operation: str) -> Component:
        """Return the settings component when it carries the requested field."""
        settings = self._require_settings(operation)
        if not hasattr(settings, field):
            raise UnsupportedOperationError(self._profile.model, operation)
        return settings

    def _require_corrections(self, operation: str) -> Component:
        """Return the correction component, or refuse an operation the model lacks."""
        if self.corrections is None:
            raise UnsupportedOperationError(self._profile.model, operation)
        return self.corrections

    @property
    def _baudrate_codes(self) -> dict[int, int]:
        """The rate-to-code map of the family, or the common table."""
        codes = self._profile.family.baudrate_codes
        return dict(codes) if codes is not None else BAUDRATE_CODES

    @property
    def _parity_names(self) -> dict[int, str]:
        """Invert the family parity map: code to name."""
        return {code: name for name, code in self._profile.family.parity_codes.items()}

    def _parity_code(self, parity: Parity | None) -> int | None:
        """Return the register code for a parity, or ``None`` when not writing one."""
        if parity is None:
            return None
        if not self._profile.family.parity_codes:
            raise UnsupportedOperationError(self._profile.model, "parity write")
        if parity not in Parity._value2member_map_:
            raise ValueOutOfRangeError("parity", int(parity), 0, 2)
        return self._code_for_parity(parity)

    def _code_for_parity(self, parity: Parity) -> int:
        """Return the register code the family uses for a parity."""
        code = self._profile.family.parity_codes.get(_PARITY_NAME_BY_VALUE[parity])
        if code is None:
            raise ValueOutOfRangeError("parity", int(parity), 0, 2)
        return code

    def _units_for_ms(self, field: str, milliseconds: int) -> int:
        """Convert a delay in milliseconds to register units of the family."""
        family = self._profile.family
        step = family.bus_delay_step_ms
        limit = family.max_return_time_steps
        if milliseconds < 0:
            raise ValueOutOfRangeError(field, milliseconds, 0, limit * step)
        if milliseconds % step:
            message = f"{field} must be a multiple of {step} ms"
            raise ValueError(message)
        units = milliseconds // step
        self._check_value(field, units, 0, limit)
        return units

    def _check_output(self, channel: int) -> None:
        if not 0 <= channel < self._profile.digital_outputs:
            raise ChannelOutOfRangeError(channel, self._profile.digital_outputs)

    def _check_input(self, channel: int) -> None:
        if not 0 <= channel < self._profile.digital_inputs:
            raise ChannelOutOfRangeError(channel, self._profile.digital_inputs)

    def _check_analog(self, channel: int) -> None:
        limit = len(self._profile.analog_inputs)
        if not 0 <= channel < limit:
            raise ChannelOutOfRangeError(channel, limit)

    @staticmethod
    def _check_do_command(command: object) -> None:
        """Reject a value that is not a generic digital-output command."""
        if not isinstance(command, DOControlCommand):
            message = f"expected a DOControlCommand, got {command!r}"
            raise ValueError(message)

    @staticmethod
    def _check_value(field: str, value: int, minimum: int, maximum: int) -> None:
        if not minimum <= value <= maximum:
            raise ValueOutOfRangeError(field, value, minimum, maximum)


def _raise_failed(report: UpdateReport) -> None:
    """Re-raise the first sub-system failure of a poll unchanged."""
    if report.failed:
        raise next(iter(report.failed.values()))


def _field(component: object, name: str) -> object:
    """Read a component field, tolerating an absent settings block."""
    return None if component is None else getattr(component, name, None)


def _as_int(value: object) -> int | None:
    """Return an integer register value, or ``None`` when nothing was read."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None
