"""Description of the N43VD04 family: four-channel voltage meter."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.families.base import CorrectionKind, DeviceFamily, ResetStyle

from .const import FAMILY_KEY, MAX_RETURN_TIME_STEPS, RETURN_TIME_STEP_MS
from .layout import build

__all__ = ["FAMILY_N43VD04"]

#: The N43VD04 line: one FC03 voltage block, coefficient correction applied by the
#: device, an address that applies immediately, 40 ms delay steps and a reset
#: through speed code 5. The family has no Product ID and no parity register.
FAMILY_N43VD04: Final = DeviceFamily(
    key=FAMILY_KEY,
    name="N43VD04",
    build=build,
    min_address=1,
    max_address=254,
    baudrates=(1200, 2400, 4800, 9600, 19200),
    baudrate_codes=MappingProxyType({1200: 0, 2400: 1, 4800: 2, 9600: 3, 19200: 4}),
    parity_codes=MappingProxyType({}),
    bus_delay_step_ms=RETURN_TIME_STEP_MS,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
    address_writable=True,
    address_applies_immediately=True,
    has_product_id=False,
    reset_style=ResetStyle.SPEED_CODE,
    reset_code=5,
    correction=CorrectionKind.COEFFICIENT,
    correction_readback=True,
)
