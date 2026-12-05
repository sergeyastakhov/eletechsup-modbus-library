"""Register layout of the PTA9B01 family: one compact block, no service block."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.errors import UnsupportedOperationError
from eletechsup_modbus_library.layouts import Layout

from .components import PTA9B01Block

if TYPE_CHECKING:
    from modbus_connection.model import Component

__all__ = ["PTA9B01Layout"]


class PTA9B01Layout(Layout):
    """One PT100 channel with a compact address/speed block."""

    def state_component(self) -> Component | None:
        """The family has no digital state."""
        return None

    def settings_component(self) -> Component | None:
        """Address, speed and auto-report; there is no 0xFB service block."""
        return PTA9B01Block(self._unit)

    def analog_component(self) -> Component | None:
        """Temperature and resistance in the same block."""
        return PTA9B01Block(self._unit)

    def corrections_component(self) -> Component | None:
        """The two write-only corrections in the same block."""
        return PTA9B01Block(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:  # noqa: ARG002
        """The family has no digital outputs."""
        raise UnsupportedOperationError(self._profile.model, "digital output")

    async def write_digital_outputs_mask(self, mask: int) -> None:  # noqa: ARG002
        """The family has no output mask."""
        raise UnsupportedOperationError(self._profile.model, "digital outputs mask")
