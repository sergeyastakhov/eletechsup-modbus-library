"""Description of the PT21A01/PT22B01 family."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.const import MAX_UNIT_ID
from eletechsup_modbus_library.families.base import CorrectionKind, DeviceFamily, ResetStyle

from .const import FAMILY_KEY, MAX_RETURN_TIME_STEPS, RETURN_TIME_STEP_MS
from .layout import build

__all__ = ["FAMILY_PT21A01"]


#: The PT21A01/PT22B01 line: one PT100 channel, a settings block at 0x00F9,
#: absolute write-only corrections and a reset frame on unit 0xFF.
FAMILY_PT21A01: Final = DeviceFamily(
    key=FAMILY_KEY,
    name="PT21A01 / PT22B01",
    build=build,
    min_address=1,
    max_address=254,
    parity_codes=MappingProxyType({"N": 0, "E": 1, "O": 2}),
    bus_delay_step_ms=RETURN_TIME_STEP_MS,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
    address_writable=True,
    address_applies_immediately=True,
    has_product_id=False,
    reset_unit_id=MAX_UNIT_ID,
    reset_style=ResetStyle.FRAME,
    correction=CorrectionKind.ABSOLUTE,
    correction_readback=False,
)
