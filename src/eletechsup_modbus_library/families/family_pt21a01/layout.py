"""Register map of the PT21A01 family: temperature, resistance and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import AnalogInputBlock, Blocks

from .blocks import PT21A01SettingsBlock
from .components import PT21A01Corrections, PT21A01Measurements, PT21A01Settings

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the analog and settings blocks of a PT21A01 or PT22B01."""
    settings = PT21A01SettingsBlock(unit, profile, PT21A01Settings(unit))
    return Blocks(
        analog_inputs=AnalogInputBlock(
            unit,
            profile,
            PT21A01Measurements(unit),
            PT21A01Corrections(unit),
        ),
        settings=settings,
    )
