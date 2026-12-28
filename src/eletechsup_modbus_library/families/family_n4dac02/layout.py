"""Register map of the N4DAC02 family: setpoints, coefficients and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import AnalogOutputBlock, Blocks, SettingsBlock

from .components import N4DAC02Coefficients, N4DAC02Outputs, N4DAC02Settings

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the analog output and settings blocks of an N4DAC02."""
    settings = SettingsBlock(unit, profile, N4DAC02Settings(unit))
    return Blocks(
        analog_outputs=AnalogOutputBlock(
            unit,
            profile,
            N4DAC02Outputs(unit),
            N4DAC02Coefficients(unit),
        ),
        settings=settings,
    )
