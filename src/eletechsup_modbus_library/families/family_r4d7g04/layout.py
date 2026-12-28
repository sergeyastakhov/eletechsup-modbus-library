"""Register map of the R4D7G04 family: masks, analog inputs and corrections."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import (
    AnalogInputBlock,
    Blocks,
    DigitalBlock,
)

from .blocks import R4D7G04SettingsBlock
from .components import (
    R4D7G04AnalogInputs,
    R4D7G04Corrections,
    R4D7G04Settings,
    R4D7G04State,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the digital, analog and settings blocks of an R4D7G04."""
    settings = R4D7G04SettingsBlock(unit, profile, R4D7G04Settings(unit))
    return Blocks(
        digital=DigitalBlock(unit, profile, R4D7G04State(unit)),
        analog_inputs=AnalogInputBlock(
            unit,
            profile,
            R4D7G04AnalogInputs(unit),
            R4D7G04Corrections(unit),
        ),
        settings=settings,
    )
