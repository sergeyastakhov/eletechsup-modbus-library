"""Register map of the PTA9B01 family: one compact block, no service block."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import (
    AnalogInputBlock,
    AutoReportSettingsBlock,
    Blocks,
)

from .components import PTA9B01Block

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the analog and settings blocks of a PTA9B01.

    Temperature, resistance, address, speed and the two corrections share one
    compact block, so each block gets its own instance of the same component.
    The family has no separate service block, but its settings live in that same
    compact block, so the settings block always exists.
    """
    settings = AutoReportSettingsBlock(unit, profile, PTA9B01Block(unit))
    return Blocks(
        analog_inputs=AnalogInputBlock(unit, profile, PTA9B01Block(unit)),
        settings=settings,
    )
