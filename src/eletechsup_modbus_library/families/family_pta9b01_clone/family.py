"""Description of the PTA9B01 clone family."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.const import CorrectionKind, ResetStyle
from eletechsup_modbus_library.families.base import DeviceFamily
from eletechsup_modbus_library.families.family_pta9b01.layout import PTA9B01Layout

__all__ = ["FAMILY_PTA9B01_CLONE"]

FAMILY_PTA9B01_CLONE_KEY: Final = "pta9b01_clone"


#: The unmarked clone: same compact map, but corrections are offsets and code 5
#: in 0x0003 switches to 115200 instead of resetting. It has no software reset.
FAMILY_PTA9B01_CLONE: Final = DeviceFamily(
    key=FAMILY_PTA9B01_CLONE_KEY,
    name="PTA9B01 clone",
    layout=PTA9B01Layout,
    min_address=1,
    max_address=247,
    parity_codes=MappingProxyType({}),
    baudrates=(1200, 2400, 4800, 9600, 19200, 115200),
    baudrate_codes=MappingProxyType({1200: 0, 2400: 1, 4800: 2, 9600: 3, 19200: 4, 115200: 5}),
    bus_delay_step_ms=1,
    max_return_time_steps=255,
    address_writable=True,
    address_applies_immediately=True,
    has_service_block=False,
    has_product_id=False,
    reset_style=ResetStyle.NONE,
    correction=CorrectionKind.OFFSET,
    correction_readback=False,
)
