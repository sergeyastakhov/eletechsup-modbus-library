"""Register layout of the 10IOAXX family: masks, coils and a settings block."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.const import COIL_OUTPUT_START
from eletechsup_modbus_library.layouts import Layout

from .components import IOAXXOutputMask, IOAXXSettings, IOAXXState

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit
    from modbus_connection.model import Component

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["IOAXXLayout"]


class IOAXXLayout(Layout):
    """State and control are bit masks; outputs are also single coils."""

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        variant: str | None = None,
    ) -> None:
        """Create the write-only mask component once."""
        super().__init__(unit, profile, variant)
        self._output_mask = IOAXXOutputMask(unit)

    def state_component(self) -> Component | None:
        """The two masks, read as two single-register requests."""
        return IOAXXState(self._unit)

    def settings_component(self) -> Component | None:
        """The settings block, unless the profile says there is none."""
        if not self._profile.family.has_service_block:
            return None
        return IOAXXSettings(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:
        """Write one coil; the coil address equals the channel number."""
        await self._unit.write_coil(COIL_OUTPUT_START + channel, on)

    async def write_digital_outputs_mask(self, mask: int) -> None:
        """Write the whole mask in one register write."""
        await self._output_mask.write("mask", mask)
