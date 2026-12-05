"""Register layout of the PTDNC04 family: four channels and a settings block."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.errors import UnsupportedOperationError
from eletechsup_modbus_library.layouts import Layout

from .components import PTDNC04Corrections, PTDNC04Measurements, PTDNC04Settings

if TYPE_CHECKING:
    from modbus_connection.model import Component

__all__ = ["PTDNC04Layout"]


class PTDNC04Layout(Layout):
    """Four PT100/PT1000 channels with a shared settings block."""

    def state_component(self) -> Component | None:
        """The family has no digital state."""
        return None

    def settings_component(self) -> Component | None:
        """The settings block, unless the family says it has none."""
        if not self._profile.family.has_service_block:
            return None
        return PTDNC04Settings(self._unit)

    def analog_component(self) -> Component | None:
        """Four temperatures and four resistances, two requests."""
        return PTDNC04Measurements(self._unit)

    def corrections_component(self) -> Component | None:
        """The eight write-only corrections, two blocks."""
        return PTDNC04Corrections(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:  # noqa: ARG002
        """The family has no digital outputs."""
        raise UnsupportedOperationError(self._profile.model, "digital output")

    async def write_digital_outputs_mask(self, mask: int) -> None:  # noqa: ARG002
        """The family has no output mask."""
        raise UnsupportedOperationError(self._profile.model, "digital outputs mask")
