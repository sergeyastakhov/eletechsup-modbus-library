"""Description of the PTA9B01 clone family."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.families.base import CorrectionKind, DeviceFamily, ResetStyle
from eletechsup_modbus_library.families.family_pta9b01.layout import build

from .const import FAMILY_KEY, MAX_RETURN_TIME_STEPS, RETURN_TIME_STEP_MS

__all__ = ["FAMILY_PTA9B01_CLONE"]


#: The unmarked clone: same compact map, but corrections are offsets and code 5
#: in 0x0003 switches to 115200 instead of resetting. It has no software reset.
FAMILY_PTA9B01_CLONE: Final = DeviceFamily(
    key=FAMILY_KEY,
    name="PTA9B01 clone",
    build=build,
    min_address=1,
    max_address=247,
    parity_codes=MappingProxyType({}),
    baudrates=(1200, 2400, 4800, 9600, 19200, 115200),
    baudrate_codes=MappingProxyType({1200: 0, 2400: 1, 4800: 2, 9600: 3, 19200: 4, 115200: 5}),
    bus_delay_step_ms=RETURN_TIME_STEP_MS,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
    address_writable=True,
    address_applies_immediately=True,
    has_product_id=False,
    has_return_time=False,
    reset_style=ResetStyle.NONE,
    correction=CorrectionKind.OFFSET,
    correction_readback=False,
)
