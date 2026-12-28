"""Register map of the N43VD04 family: voltages, coefficients and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import AnalogInputBlock, Blocks, SettingsBlock

from .components import N43VD04Corrections, N43VD04Measurements, N43VD04Settings

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the analog and settings blocks of an N43VD04."""
    settings = SettingsBlock(unit, profile, N43VD04Settings(unit))
    return Blocks(
        analog_inputs=AnalogInputBlock(
            unit,
            profile,
            N43VD04Measurements(unit),
            N43VD04Corrections(unit),
        ),
        settings=settings,
    )
