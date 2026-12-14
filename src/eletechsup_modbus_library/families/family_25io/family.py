"""Description of the 25IO family: N inputs and N field outputs on RS485."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.families.base import DeviceFamily, ResetStyle

from .const import FAMILY_KEY, MAX_RETURN_TIME_STEPS, RETURN_TIME_STEP_MS
from .layout import build

__all__ = ["FAMILY_25IO"]

#: The 25IO line: two command sets behind the M0 jumper, DIP address, 1 ms delay.
#: The parity codes are the live ones: the document's table says 1 odd and 2 even,
#: the module speaks even at 1 and odd at 2.
FAMILY_25IO: Final = DeviceFamily(
    key=FAMILY_KEY,
    name="25IO",
    build=build,
    # 0 is the Modbus broadcast: the family declares 1..63 for callers, which
    # must not bind a unit to 0.
    min_address=1,
    max_address=63,
    baudrates=(1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200),
    baudrate_codes={
        1200: 0,
        2400: 1,
        4800: 2,
        9600: 3,
        19200: 4,
        38400: 5,
        57600: 6,
        115200: 7,
    },
    parity_codes={"N": 0, "E": 1, "O": 2},
    bus_delay_step_ms=RETURN_TIME_STEP_MS,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
    address_writable=False,
    baudrate_writable=True,
    has_product_id=True,
    reset_style=ResetStyle.FRAME,
    reset_unit_id=None,
    correction=None,
)
