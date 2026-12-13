"""Settings block of the PTDNC04 family: resolution and restart timeout."""

from __future__ import annotations

from eletechsup_modbus_library.blocks import AutoReportSettingsBlock
from eletechsup_modbus_library.const import TemperatureResolution

__all__ = ["PTDNC04SettingsBlock"]

_WORD_MAX = 0xFFFF


def _require_resolution(resolution: object) -> TemperatureResolution:
    """Reject anything that is not a resolution, even if it is an int."""
    if not isinstance(resolution, TemperatureResolution):
        message = f"expected a TemperatureResolution, got {resolution!r}"
        raise ValueError(message)
    return resolution


class PTDNC04SettingsBlock(AutoReportSettingsBlock):
    """The settings of a PTDNC04, with its resolution and restart timeout."""

    @property
    def resolution(self) -> TemperatureResolution | None:
        """The temperature step, if the block was read."""
        code = self._word("resolution")
        if code is None:
            return None
        return (
            TemperatureResolution(code)
            if code in TemperatureResolution._value2member_map_
            else None
        )

    async def set_resolution(self, resolution: TemperatureResolution) -> None:
        """Set the temperature step and verify it."""
        await self._write("resolution", int(_require_resolution(resolution)))

    @property
    def timeout(self) -> int | None:
        """The restart timeout in seconds, if the block was read."""
        return self._word("timeout")

    async def set_timeout(self, seconds: int) -> None:
        """Set the restart timeout in seconds and verify it."""
        self._check_value("timeout", seconds, 0, _WORD_MAX)
        await self._write("timeout", seconds)
