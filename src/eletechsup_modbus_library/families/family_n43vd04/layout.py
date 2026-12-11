"""Register layout of the N43VD04 family: four voltages, coefficients and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.errors import UnsupportedOperationError
from eletechsup_modbus_library.layouts import Layout

from .components import N43VD04Corrections, N43VD04Measurements, N43VD04Settings

if TYPE_CHECKING:
    from modbus_connection.model import Component

__all__ = ["N43VD04Layout"]


class N43VD04Layout(Layout):
    """A measurement-only map: FC03 voltages, coefficients and link settings."""

    def state_component(self) -> Component | None:
        """The family has no masks or digital state."""
        return None

    def settings_component(self) -> Component | None:
        """The four-register settings block, without 0x00FF."""
        if not self._profile.family.has_service_block:
            return None
        return N43VD04Settings(self._unit)

    def analog_component(self) -> Component | None:
        """Four voltages read in one holding block."""
        return N43VD04Measurements(self._unit)

    def corrections_component(self) -> Component | None:
        """Four readable coefficient registers."""
        return N43VD04Corrections(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:  # noqa: ARG002
        """Refuse a single output: the model has no outputs."""
        raise UnsupportedOperationError(self._profile.model, "digital output")

    async def write_digital_outputs_mask(self, mask: int) -> None:  # noqa: ARG002
        """Refuse a mask write: the model has no outputs."""
        raise UnsupportedOperationError(self._profile.model, "digital outputs mask")
