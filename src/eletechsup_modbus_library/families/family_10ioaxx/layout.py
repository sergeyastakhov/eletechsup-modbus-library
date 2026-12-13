"""Register map of the 10IOAXX family: masks, coils and a settings block."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import Blocks, DigitalBlock

from .blocks import IOAXXSettingsBlock
from .components import IOAXXSettings, IOAXXState

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the digital and settings blocks of a 10IOAXX model."""
    settings = IOAXXSettingsBlock(unit, profile, IOAXXSettings(unit))
    return Blocks(
        digital=DigitalBlock(unit, profile, IOAXXState(unit)),
        settings=settings,
    )
