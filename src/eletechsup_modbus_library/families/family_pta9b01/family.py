"""Description of the original PTA9B01 family."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.families.base import CorrectionKind, DeviceFamily, ResetStyle

from .const import FAMILY_KEY, MAX_RETURN_TIME_STEPS, RETURN_TIME_STEP_MS
from .layout import build

__all__ = ["FAMILY_PTA9B01"]


#: The original PTA9B01: compact map, fixed 8N1 format, speed 9600 by default
#: and codes 0-4, no service block, absolute write-only corrections and a
#: speed-code reset (5 in 0x0003).
FAMILY_PTA9B01: Final = DeviceFamily(
    key=FAMILY_KEY,
    name="PTA9B01",
    build=build,
    min_address=1,
    max_address=247,
    parity_codes=MappingProxyType({}),
    baudrates=(1200, 2400, 4800, 9600, 19200),
    bus_delay_step_ms=RETURN_TIME_STEP_MS,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
    address_writable=True,
    address_applies_immediately=True,
    has_product_id=False,
    has_return_time=False,
    reset_style=ResetStyle.SPEED_CODE,
    reset_code=5,
    correction=CorrectionKind.ABSOLUTE,
    correction_readback=False,
)
