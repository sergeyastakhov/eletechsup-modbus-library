"""Register map of the 25IO family: the digital block and the settings block."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import Blocks

from .blocks import DualCommandSetDigitalBlock, IO25SettingsBlock
from .components import IO25Settings

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the digital and settings blocks of a 25IO model."""
    settings = IO25SettingsBlock(unit, profile, IO25Settings(unit))
    return Blocks(
        digital=DualCommandSetDigitalBlock(unit, profile),
        settings=settings,
    )
