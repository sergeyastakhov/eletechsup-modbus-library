"""Register-map layouts: what a family's addresses mean.

A layout is behaviour, not a label: it decides which components exist, how
state is read and how an output is written. A new family adds a subclass here
instead of adding branches in the device object.

The known shapes of Eletechsup maps, for reference when a family is added:

- **mask registers** (10IOAXX, R4D7G04, 25IO in its second command set):
  `0x0080` is the output mask, `0x0090` the input mask, one bit per channel,
  outputs are also single coils `0x0000` and up.
- **command registers** (RYR, 25IO in its first command set): control is a
  command word per channel — `0x0100` open, `0x0200` close, `0x0300` toggle,
  `0x0500` pulse, `0x06XX` delay in seconds; the same addresses are coils in
  the other command set, so the layout must come from the configuration. RYR
  also exposes the relay state as a mask in `0x0080`-`0x0081`, but that is how
  this layout reads state, not a second layout for the family.
- **measurement block** (PT100/PT1000 families): reading `0x0000`, resistance
  `0x0020`, correction of the reading `0x0040`, correction of the resistance
  `0x0060`, corrections are write-only.
- **compact map** (PTA9B01): value, raw value, address, baud rate, corrections
  and auto-report all sit in `0x0000`-`0x0006`, and there is no service block.
- **analog inputs only** (N4AIA, N4VIA02, N43VD04): current and voltage
  channels with a per-channel correction coefficient, no outputs.

Only the mask layout is implemented in this version: it is the one 10IOAXX
needs, and the others arrive together with their families.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from .components import OutputMask, Settings, State
from .const import COIL_OUTPUT_START

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit
    from modbus_connection.model import Component

    from .profiles import DeviceProfile


class Layout(ABC):
    """Register map semantics of one family.

    The device object does not know which registers its layout uses: it asks
    the layout for the components to poll and lets the layout write outputs.
    """

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        variant: str | None = None,
    ) -> None:
        """Keep the unit, the profile and the chosen hardware variant."""
        self._unit = unit
        self._profile = profile
        self._variant = variant

    @property
    def variant(self) -> str | None:
        """The hardware variant this layout is bound to, if the family has any."""
        return self._variant

    @abstractmethod
    def state_component(self) -> Component | None:
        """Return the component that holds the readable state, if there is one."""

    @abstractmethod
    def settings_component(self) -> Component | None:
        """Return the settings block component, if the family has one."""

    @abstractmethod
    async def write_digital_output(self, channel: int, *, on: bool) -> None:
        """Switch one digital output using the family's write form."""

    @abstractmethod
    async def write_digital_outputs_mask(self, mask: int) -> None:
        """Write every digital output at once, if the family allows it."""


class MaskRegistersLayout(Layout):
    """State and control are bit masks; outputs are also single coils."""

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        variant: str | None = None,
    ) -> None:
        """Create the write-only mask component once."""
        super().__init__(unit, profile, variant)
        self._output_mask = OutputMask(unit)

    def state_component(self) -> Component | None:
        """The two masks, read as two single-register requests."""
        return State(self._unit)

    def settings_component(self) -> Component | None:
        """The settings block, unless the profile says there is none."""
        if not self._profile.family.has_service_block:
            return None
        return Settings(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:
        """Write one coil; the coil address equals the channel number."""
        await self._unit.write_coil(COIL_OUTPUT_START + channel, on)

    async def write_digital_outputs_mask(self, mask: int) -> None:
        """Write the whole mask in one register write."""
        await self._output_mask.write("mask", mask)


__all__ = ["Layout", "MaskRegistersLayout"]
