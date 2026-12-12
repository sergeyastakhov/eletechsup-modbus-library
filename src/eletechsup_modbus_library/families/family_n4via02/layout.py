"""Register map of the N4VIA02 family: two measurement windows and calibration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import (
    AnalogBlock,
    Blocks,
    ServiceBlock,
    SettingsBlock,
)

from .components import (
    N4VIA02Corrections,
    N4VIA02Measurements,
    N4VIA02Service,
    N4VIA02Settings,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the analog, settings and diagnostic blocks of an N4VIA02.

    The undocumented block 0x00A0-0x00A3 is a service block: it is not part of
    the poll and is read only when a caller asks for it.
    """
    settings = SettingsBlock(unit, profile, N4VIA02Settings(unit))
    return Blocks(
        analog=AnalogBlock(
            unit,
            profile,
            N4VIA02Measurements(unit),
            N4VIA02Corrections(unit),
            settings=settings,
        ),
        settings=settings,
        service=ServiceBlock(unit, profile, N4VIA02Service(unit)),
    )
