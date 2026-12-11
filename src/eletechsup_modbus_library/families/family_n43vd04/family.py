"""Description of the N43VD04 family: four-channel voltage meter."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.const import CorrectionKind, ResetStyle
from eletechsup_modbus_library.families.base import DeviceFamily

from .layout import N43VD04Layout

__all__ = ["FAMILY_N43VD04"]

FAMILY_N43VD04_KEY: Final = "n43vd04"

#: The N43VD04 line: one FC03 voltage block, coefficient correction applied by the
#: device, an address that applies immediately, 40 ms delay steps and a reset
#: through speed code 5. The family has no Product ID and no parity register.
FAMILY_N43VD04: Final = DeviceFamily(
    key=FAMILY_N43VD04_KEY,
    name="N43VD04",
    layout=N43VD04Layout,
    min_address=1,
    max_address=254,
    baudrates=(1200, 2400, 4800, 9600, 19200),
    baudrate_codes=MappingProxyType({1200: 0, 2400: 1, 4800: 2, 9600: 3, 19200: 4}),
    parity_codes=MappingProxyType({}),
    bus_delay_step_ms=40,
    max_return_time_steps=25,
    address_writable=True,
    address_applies_immediately=True,
    has_product_id=False,
    has_service_block=True,
    reset_style=ResetStyle.SPEED_CODE,
    reset_code=5,
    correction=CorrectionKind.COEFFICIENT,
    correction_readback=True,
)
