"""The device object: one Modbus unit over a mask-layout register map."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from modbus_connection.model import Device

from .const import (
    BAUDRATE_CODES,
    BAUDRATES,
    FACTORY_RESET_VALUE,
    MAX_AUTO_REPORT_SECONDS,
    Parity,
    RelationMode,
)
from .errors import (
    ChannelOutOfRangeError,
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

__all__ = ["EletechsupDevice", "SettingsSnapshot"]

_PARITY_BY_NAME: Final[dict[str, Parity]] = {
    "N": Parity.NONE,
    "O": Parity.ODD,
    "E": Parity.EVEN,
}
_PARITY_NAME_BY_VALUE: Final[dict[Parity, str]] = {
    parity: name for name, parity in _PARITY_BY_NAME.items()
}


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


class EletechsupDevice(Device):
    """A single Eletechsup module of the mask layout on the bus.

    The object never opens a connection: it runs on the Modbus unit it is
    given, so the transport stays with the caller. It also carries no register
    addresses of its own: the layout it is given decides which components exist
    and how an output is written.

    Signal accessors name the signal kind (``digital_output``,
    ``digital_input``) instead of a bare ``output``/``input``: the same family
    grows analog channels, and a generic name would then read as if every
    channel were a bit.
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

    @property
    def profile(self) -> DeviceProfile:
        """The model profile this object serves."""
        return self._profile

    @property
    def variant(self) -> str | None:
        """The hardware variant in use, if the family has any."""
        return self._variant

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

    @property
    def digital_outputs_mask(self) -> int | None:
        """The relay (or field-effect) output mask as last read."""
        return _as_int(getattr(self.state, "outputs", None))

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
        rate = None if code is None else BAUDRATES.get(code)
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
        )

    async def async_read_raw(self, names: Iterable[str] | None = None) -> Raw:
        """Read raw registers of the named sub-systems, defaulting to all of them.

        The registers are read straight from the unit, not through the
        components, so a dump taken for diagnostics does not replace the values
        the entities are showing and does not notify listeners.
        """
        await self.async_ensure_setup()
        raw: Raw = {}
        for name in names or ("state", "settings"):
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
        """Set the auto-report period and verify it."""
        self._check_value("auto report", seconds, 0, MAX_AUTO_REPORT_SECONDS)
        await self._write_settings("auto_report", seconds)

    async def async_set_return_time(self, milliseconds: int) -> None:
        """Set the answer delay and verify it.

        The register counts steps of the family (1 ms or 40 ms), so the delay
        must be a multiple of the profile's step.
        """
        units = self._units_for_ms("return time", milliseconds)
        await self._write_settings("return_time", units)

    async def async_write_bus_address(self, address: int) -> None:
        """Write the bus address and verify the device kept it.

        A family whose address is set by switches does not accept the write at all,
        so the call is refused before a frame instead of failing the read-back.
        """
        if not self._profile.family.address_writable:
            raise UnsupportedOperationError(self._profile.model, "bus address write")
        self._check_value(
            "bus address",
            address,
            self._profile.family.min_address,
            self._profile.family.max_address,
        )
        await self._write_settings("address", address, label="bus_address")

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
        and the codes differ between families.
        """
        settings = self._require_settings("link settings")
        if baudrate is None and parity is None:
            message = "nothing to write: pass baudrate, parity or both"
            raise ValueError(message)
        baud_code = None
        if baudrate is not None:
            if baudrate not in self._profile.family.baudrates:
                raise UnsupportedValueError("baudrate", baudrate, self._profile.family.baudrates)
            baud_code = BAUDRATE_CODES[baudrate]
        parity_code = None
        if parity is not None:
            if parity not in Parity._value2member_map_:
                raise ValueOutOfRangeError("parity", int(parity), 0, 2)
            parity_code = self._code_for_parity(parity)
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

    async def async_factory_reset(self) -> None:
        """Reset the device to factory defaults.

        The reset is written once and not verified: after it the device changes
        speed, parity, address and return time, so a read-back would fail for
        reasons that are not an error. The device goes silent for about half a
        second and comes back at 9600 baud, parity none, address 1, factory
        defaults in every settings register.
        """
        settings = self._require_settings("factory reset")
        await settings.write("factory_reset", FACTORY_RESET_VALUE)

    async def _write_settings(self, field: str, value: int, *, label: str | None = None) -> None:
        """Write a settings field, then read the block back and compare."""
        settings = self._require_settings(field)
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

    @property
    def _parity_names(self) -> dict[int, str]:
        """Invert the family parity map: code to name."""
        return {code: name for name, code in self._profile.family.parity_codes.items()}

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
