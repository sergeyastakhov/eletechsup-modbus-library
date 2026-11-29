"""The device object: one Modbus unit over a mask-layout register map."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from modbus_connection.model import Device

from .const import (
    BAUDRATE_CODES,
    BAUDRATES,
    FACTORY_RESET_VALUE,
    MAX_ADDRESS,
    MAX_AUTO_REPORT_SECONDS,
    MAX_RETURN_TIME_MS,
    MIN_ADDRESS,
    Parity,
    RelationMode,
)
from .errors import (
    ChannelOutOfRangeError,
    ValueNotStoredError,
    ValueOutOfRangeError,
)
from .profiles import DeviceProfile, ensure_variant

if TYPE_CHECKING:
    from collections.abc import Iterable

    from modbus_connection import ModbusUnit
    from modbus_connection.model import Raw

__all__ = ["EletechsupDevice", "SettingsSnapshot"]

_PARITY_BY_NAME: Final[dict[str, Parity]] = {
    "N": Parity.NONE,
    "O": Parity.ODD,
    "E": Parity.EVEN,
}
_PARITY_NAME_BY_VALUE: Final[dict[Parity, str]] = {
    parity: name for name, parity in _PARITY_BY_NAME.items()
}
_BAUDRATE_MIN: Final = min(BAUDRATES.values())
_BAUDRATE_MAX: Final = max(BAUDRATES.values())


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
    given, so the transport stays with the caller.

    Signal accessors name the signal kind (``digital_output``,
    ``digital_input``) instead of a bare ``output``/``input``: the same
    family grows analog channels, and a generic name would then read as if
    every channel were a bit.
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
        self.layout = profile.layout(unit, profile)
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
        """Read both masks."""
        await self.async_poll(("state",))

    async def async_update_settings(self) -> None:
        """Read the settings block in one request."""
        await self.async_poll(("settings",))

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
        self._check_channel(channel)
        mask = self.digital_outputs_mask
        return None if mask is None else bool(mask >> channel & 1)

    def digital_input(self, channel: int) -> bool | None:
        """Return the last known state of one discrete input."""
        self._check_channel(channel)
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
        """The configured baud rate in bit/s, or ``None`` for an unknown code."""
        code = _as_int(_field(self.settings, "baudrate_code"))
        return None if code is None else BAUDRATES.get(code)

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
            return_time_ms=None if raw_time is None else raw_time * self._profile.bus_delay_step_ms,
            address=_as_int(_field(self.settings, "address")),
            baudrate=self.baudrate,
            parity=self.parity,
        )

    async def async_read_raw(self, names: Iterable[str] | None = None) -> Raw:
        """Read raw registers of the named sub-systems, defaulting to all of them."""
        return await super().async_read_raw(names or ("state", "settings"))

    async def async_set_digital_output(self, channel: int, *, on: bool) -> None:
        """Switch one digital output with a single-coil write.

        A coil write touches only its channel, so it cannot revert a relay
        switched by somebody else between two polls. The channel count comes
        from the profile, so models with more channels need no new code.
        """
        self._check_channel(channel)
        await self.layout.write_digital_output(channel, on=on)

    async def async_write_digital_outputs_mask(self, mask: int) -> None:
        """Write the whole output mask in one register write.

        This overwrites every channel at once, so an output switched by
        somebody else between the last poll and this call is silently
        reverted. Prefer ``async_set_digital_output`` unless the whole mask is
        meant to change.
        """
        maximum = (1 << self._profile.digital_outputs) - 1
        if not 0 <= mask <= maximum:
            raise ValueOutOfRangeError("outputs mask", mask, 0, maximum)
        await self.layout.write_digital_outputs_mask(mask)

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
        """Write the bus address and verify the device kept it."""
        self._check_value("bus address", address, MIN_ADDRESS, MAX_ADDRESS)
        await self._write_settings("address", address)

    async def async_write_link_settings(
        self,
        *,
        baudrate: int | None = None,
        parity: Parity | None = None,
    ) -> None:
        """Write baud rate and parity, then verify both.

        The device keeps answering with the old parameters until it is power
        cycled, so the read-back right after the write is the only check.
        """
        if self.settings is None:
            message = f"{self._profile.model} has no settings block"
            raise NotImplementedError(message)
        if baudrate is None and parity is None:
            message = "nothing to write: pass baudrate, parity or both"
            raise ValueError(message)
        if baudrate is not None and baudrate not in BAUDRATE_CODES:
            raise ValueOutOfRangeError("baudrate", baudrate, _BAUDRATE_MIN, _BAUDRATE_MAX)
        if parity is not None and parity not in Parity._value2member_map_:
            raise ValueOutOfRangeError("parity", int(parity), 0, 2)
        if baudrate is not None:
            await self.settings.write("baudrate_code", BAUDRATE_CODES[baudrate])
        if parity is not None:
            await self.settings.write("parity_code", self._code_for_parity(parity))
        await self.async_update_settings()
        if baudrate is not None and self.baudrate != baudrate:
            raise ValueNotStoredError(
                "baudrate", baudrate, _as_int(getattr(self.settings, "baudrate_code", None)) or 0
            )
        if parity is not None and self.parity != parity:
            raise ValueNotStoredError(
                "parity", int(parity), _as_int(getattr(self.settings, "parity_code", None)) or 0
            )

    async def async_factory_reset(self) -> None:
        """Reset the device to factory defaults.

        The reset is written once and not verified: after it the device changes
        speed, parity, address and return time, so a read-back would fail for
        reasons that are not an error. The device goes silent for about half a
        second and comes back at 9600 baud, parity none, address 1, factory
        defaults in every settings register.
        """
        if self.settings is None:
            message = f"{self._profile.model} has no settings block"
            raise NotImplementedError(message)
        await self.settings.write("factory_reset", FACTORY_RESET_VALUE)

    async def _write_settings(self, field: str, value: int) -> None:
        """Write a settings field, then read the block back and compare."""
        if self.settings is None:
            message = f"{self._profile.model} has no settings block"
            raise NotImplementedError(message)
        await self.settings.write(field, value)
        await self.async_update_settings()
        stored = _as_int(getattr(self.settings, field, None))
        if stored != value:
            raise ValueNotStoredError(field, value, stored if stored is not None else -1)

    @property
    def _parity_names(self) -> dict[int, str]:
        """Invert the family parity map: code to name."""
        return {code: name for name, code in self._profile.parity_codes.items()}

    def _code_for_parity(self, parity: Parity) -> int:
        """Return the register code the family uses for a parity."""
        code = self._profile.parity_codes.get(_PARITY_NAME_BY_VALUE[parity])
        if code is None:
            raise ValueOutOfRangeError("parity", int(parity), 0, 2)
        return code

    def _units_for_ms(self, field: str, milliseconds: int) -> int:
        """Convert a delay in milliseconds to register units of the family."""
        step = self._profile.bus_delay_step_ms
        if milliseconds < 0:
            raise ValueOutOfRangeError(field, milliseconds, 0, MAX_RETURN_TIME_MS * step)
        if milliseconds % step:
            message = f"{field} must be a multiple of {step} ms"
            raise ValueError(message)
        units = milliseconds // step
        self._check_value(field, units, 0, MAX_RETURN_TIME_MS)
        return units

    def _check_channel(self, channel: int) -> None:
        if not 0 <= channel < self._profile.digital_outputs:
            raise ChannelOutOfRangeError(channel, self._profile.digital_outputs)

    @staticmethod
    def _check_value(field: str, value: int, minimum: int, maximum: int) -> None:
        if not minimum <= value <= maximum:
            raise ValueOutOfRangeError(field, value, minimum, maximum)


def _field(component: object, name: str) -> object:
    """Read a component field, tolerating an absent settings block."""
    return None if component is None else getattr(component, name, None)


def _as_int(value: object) -> int | None:
    """Return an integer register value, or ``None`` when nothing was read."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None
