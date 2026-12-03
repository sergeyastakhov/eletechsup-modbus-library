"""Register layout of the R4D7G04 family: masks, analog inputs and corrections."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.const import COIL_OUTPUT_START
from eletechsup_modbus_library.layouts import Layout

from .components import (
    R4D7G04AnalogInputs,
    R4D7G04Corrections,
    R4D7G04OutputMask,
    R4D7G04Settings,
    R4D7G04State,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit
    from modbus_connection.model import Component

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["R4D7G04Layout"]


class R4D7G04Layout(Layout):
    """Masks and coils like 10IOAXX, plus an analog block and its corrections.

    It does not inherit the 10IOAXX layout: the mask code is small, and coupling
    two families is worse than a short copy. A shared base arrives with the third
    family that needs it.
    """

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        variant: str | None = None,
    ) -> None:
        """Create the write-only mask component once."""
        super().__init__(unit, profile, variant)
        self._output_mask = R4D7G04OutputMask(unit)

    def state_component(self) -> Component | None:
        """The two masks, read as two single-register requests."""
        return R4D7G04State(self._unit)

    def settings_component(self) -> Component | None:
        """The settings block, unless the family says it has none."""
        if not self._profile.family.has_service_block:
            return None
        return R4D7G04Settings(self._unit)

    def analog_component(self) -> Component | None:
        """The three analog words, read as one request."""
        return R4D7G04AnalogInputs(self._unit)

    def corrections_component(self) -> Component | None:
        """The three correction coefficients, read as one request."""
        return R4D7G04Corrections(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:
        """Write one coil; the coil address equals the channel number."""
        await self._unit.write_coil(COIL_OUTPUT_START + channel, on)

    async def write_digital_outputs_mask(self, mask: int) -> None:
        """Write the whole mask in one register write."""
        await self._output_mask.write("mask", mask)
