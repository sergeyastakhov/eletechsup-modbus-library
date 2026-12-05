"""Description of the original PTA9B01 family."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.const import CorrectionKind, ResetStyle
from eletechsup_modbus_library.families.base import DeviceFamily

from .layout import PTA9B01Layout

__all__ = ["FAMILY_PTA9B01"]

FAMILY_PTA9B01_KEY: Final = "pta9b01"


#: The original PTA9B01: compact map, fixed 8N1 format, speed 9600 by default
#: and codes 0-4, no service block, absolute write-only corrections and a
#: speed-code reset (5 in 0x0003).
FAMILY_PTA9B01: Final = DeviceFamily(
    key=FAMILY_PTA9B01_KEY,
    name="PTA9B01",
    layout=PTA9B01Layout,
    min_address=1,
    max_address=247,
    parity_codes=MappingProxyType({}),
    baudrates=(1200, 2400, 4800, 9600, 19200),
    bus_delay_step_ms=1,
    max_return_time_steps=255,
    address_writable=True,
    address_applies_immediately=True,
    has_service_block=False,
    has_product_id=False,
    reset_style=ResetStyle.SPEED_CODE,
    reset_code=5,
    correction=CorrectionKind.ABSOLUTE,
    correction_readback=False,
)
