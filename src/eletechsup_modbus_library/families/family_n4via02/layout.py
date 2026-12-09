"""Register layout of the N4VIA02 family: two measurement windows and calibration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.errors import UnsupportedOperationError
from eletechsup_modbus_library.layouts import Layout

from .components import (
    N4VIA02Corrections,
    N4VIA02Measurements,
    N4VIA02Service,
    N4VIA02Settings,
)

if TYPE_CHECKING:
    from modbus_connection.model import Component

__all__ = ["N4VIA02Layout"]


class N4VIA02Layout(Layout):
    """A measurement-only map: no relays, no discrete inputs and no state block.

    The two measurement windows are one component with two register ranges, so
    a poll sends exactly two requests. The undocumented block 0x00A0-0x00A3 is
    a component of its own: it is not part of the poll and is read only when a
    caller asks for it.
    """

    def state_component(self) -> Component | None:
        """The model has no state block: measurements are its only readings."""
        return None

    def settings_component(self) -> Component | None:
        """The settings block, unless the family says it has none."""
        if not self._profile.family.has_service_block:
            return None
        return N4VIA02Settings(self._unit)

    def analog_component(self) -> Component | None:
        """Both currents and both voltages, read as two requests."""
        return N4VIA02Measurements(self._unit)

    def corrections_component(self) -> Component | None:
        """The four write-only calibration words in two pairs."""
        return N4VIA02Corrections(self._unit)

    def service_component(self) -> Component:
        """The undocumented block, for an explicit diagnostic read only."""
        return N4VIA02Service(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:  # noqa: ARG002
        """Refuse a single-output write: the model has no outputs."""
        raise UnsupportedOperationError(self._profile.model, "digital output")

    async def write_digital_outputs_mask(self, mask: int) -> None:  # noqa: ARG002
        """Refuse a mask write: the model has no outputs."""
        raise UnsupportedOperationError(self._profile.model, "digital outputs mask")
