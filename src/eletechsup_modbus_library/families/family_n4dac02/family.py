"""Description of the N4DAC02 family: two voltage outputs by Modbus RTU."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.families.base import DeviceFamily, ResetStyle

from .const import (
    FAMILY_KEY,
    MAX_ADDRESS,
    MAX_RETURN_TIME_STEPS,
    RESET_CODE,
    RETURN_TIME_STEP_MS,
)
from .layout import build

__all__ = ["FAMILY_N4DAC02"]

#: Two voltage outputs, coefficients and a settings window without a Product ID,
#: parity, answer delay or auto-report. Speed changes need a power cycle, while
#: setpoints and coefficients survive ordinary power cycles; code 5 is the reset.
FAMILY_N4DAC02: Final = DeviceFamily(
    key=FAMILY_KEY,
    name="N4DAC02",
    build=build,
    min_address=1,
    max_address=MAX_ADDRESS,
    baudrates=(1200, 2400, 4800, 9600, 19200),
    baudrate_codes=MappingProxyType(
        {1200: 0, 2400: 1, 4800: 2, 9600: 3, 19200: 4},
    ),
    parity_codes=MappingProxyType({}),
    bus_delay_step_ms=RETURN_TIME_STEP_MS,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
    address_writable=True,
    address_applies_immediately=True,
    bus_settings_need_power_cycle=True,
    has_product_id=False,
    has_return_time=False,
    reset_style=ResetStyle.SPEED_CODE,
    reset_code=RESET_CODE,
    setpoints_volatile=False,
)
