"""Description of the R4D7G04 family: four relays, two inputs, three analog channels."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.families.base import CorrectionKind, DeviceFamily, ResetStyle

from .const import FAMILY_KEY, MAX_RETURN_TIME_STEPS, RETURN_TIME_STEP_MS
from .layout import build

__all__ = ["FAMILY_R4D7G04"]


#: The R4D7G04 line: mask registers, a writable address, a 40 ms return-time step,
#: reordered parity codes and no Product ID register.
#:
#: The factory reset is speed code 8 in ``0x00FE`` sent to the module address. The
#: documented ``FF 06 00 FB 00 00`` frame also works, but it reaches every module
#: on the bus, so the address form is used instead.
FAMILY_R4D7G04: Final = DeviceFamily(
    key=FAMILY_KEY,
    name="R4D7G04",
    build=build,
    min_address=1,
    max_address=248,
    parity_codes=MappingProxyType({"N": 0, "E": 1, "O": 2}),
    bus_delay_step_ms=RETURN_TIME_STEP_MS,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
    address_writable=True,
    address_applies_immediately=True,
    has_product_id=False,
    reset_style=ResetStyle.SPEED_CODE,
    reset_code=8,
    correction=CorrectionKind.COEFFICIENT,
)
