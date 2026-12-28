"""Register map of the PTDNC04 family: four channels, corrections and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import AnalogInputBlock, Blocks

from .blocks import PTDNC04SettingsBlock
from .components import (
    PTDNC04Corrections,
    PTDNC04Measurements,
    PTDNC04Settings,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the analog and settings blocks of a PTDNC04.

    The analog block also gets the settings block: the temperature resolution is
    a device setting, and the channel decode reads it from there.
    """
    settings = PTDNC04SettingsBlock(unit, profile, PTDNC04Settings(unit))
    return Blocks(
        analog_inputs=AnalogInputBlock(
            unit,
            profile,
            PTDNC04Measurements(unit),
            PTDNC04Corrections(unit),
            scale=lambda: settings.resolution,
        ),
        settings=settings,
    )
