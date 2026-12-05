"""Register layout of the PT21A01 family: temperature, resistance and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.errors import UnsupportedOperationError
from eletechsup_modbus_library.layouts import Layout

from .components import PT21A01Corrections, PT21A01Measurements, PT21A01Settings

if TYPE_CHECKING:
    from modbus_connection.model import Component

__all__ = ["PT21A01Layout"]


class PT21A01Layout(Layout):
    """One PT100 channel: no masks, no coils, no digital outputs."""

    def state_component(self) -> Component | None:
        """The family has no digital state."""
        return None

    def settings_component(self) -> Component | None:
        """The settings block, unless the family says it has none."""
        if not self._profile.family.has_service_block:
            return None
        return PT21A01Settings(self._unit)

    def analog_component(self) -> Component | None:
        """Temperature and resistance, two single-register requests."""
        return PT21A01Measurements(self._unit)

    def corrections_component(self) -> Component | None:
        """The two write-only corrections."""
        return PT21A01Corrections(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:  # noqa: ARG002
        """The family has no digital outputs."""
        raise UnsupportedOperationError(self._profile.model, "digital output")

    async def write_digital_outputs_mask(self, mask: int) -> None:  # noqa: ARG002
        """The family has no output mask."""
        raise UnsupportedOperationError(self._profile.model, "digital outputs mask")
