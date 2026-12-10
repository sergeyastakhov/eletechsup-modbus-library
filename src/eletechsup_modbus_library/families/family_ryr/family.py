"""Description of the RYR family: relay modules without inputs."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.const import ResetStyle
from eletechsup_modbus_library.families.base import DeviceFamily

from .constants import (
    RYR_FAMILY_KEY,
    RYR_MAX_RETURN_TIME_STEPS,
    RYR_RETURN_TIME_STEP_MS,
)
from .layout import RYRLayout

__all__ = ["FAMILY_RYR"]


#: The RYR line: relay masks, command registers, DIP address and DIP speed.
FAMILY_RYR: Final = DeviceFamily(
    key=RYR_FAMILY_KEY,
    name="RYR",
    layout=RYRLayout,
    # 0 is the Modbus broadcast: the family declares 1..63 for callers, which
    # must not bind a unit to 0.
    min_address=1,
    max_address=63,
    baudrates=(9600, 19200, 38400, 115200),
    baudrate_codes={9600: 0, 19200: 1, 38400: 2, 115200: 3},
    # The device documents 0 none, 1 even, 2 odd, which is not the common map.
    parity_codes={"N": 0, "E": 1, "O": 2},
    bus_delay_step_ms=RYR_RETURN_TIME_STEP_MS,
    max_return_time_steps=RYR_MAX_RETURN_TIME_STEPS,
    address_writable=False,
    baudrate_writable=False,
    has_service_block=True,
    has_product_id=False,
    reset_style=ResetStyle.FRAME,
    reset_unit_id=None,
    correction=None,
)
