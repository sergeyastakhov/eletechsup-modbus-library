"""Settings block of the PT21A01 family: the temperature unit."""

from __future__ import annotations

from eletechsup_modbus_library.blocks import AutoReportSettingsBlock
from eletechsup_modbus_library.const import TemperatureUnit

__all__ = ["PT21A01SettingsBlock"]


def _require_unit(unit: object) -> TemperatureUnit:
    """Reject anything that is not a temperature unit, even if it is an int."""
    if not isinstance(unit, TemperatureUnit):
        message = f"expected a TemperatureUnit, got {unit!r}"
        raise ValueError(message)
    return unit


class PT21A01SettingsBlock(AutoReportSettingsBlock):
    """The settings of a PT21A01, with the unit the device reports in."""

    @property
    def temperature_unit(self) -> TemperatureUnit | None:
        """The unit the device reports temperature in, if it was read."""
        code = self._word("temperature_unit")
        if code is None:
            return None
        return TemperatureUnit(code) if code in TemperatureUnit._value2member_map_ else None

    async def set_temperature_unit(self, unit: TemperatureUnit) -> None:
        """Set the temperature unit and verify it."""
        await self._write("temperature_unit", int(_require_unit(unit)))
