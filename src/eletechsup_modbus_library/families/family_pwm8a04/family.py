"""Description of the PWM8A04 family: three-channel PWM generator."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.const import ResetStyle
from eletechsup_modbus_library.families.base import DeviceFamily

from .components import MAX_ADDRESS, MAX_RETURN_TIME_STEPS
from .layout import build

__all__ = ["FAMILY_PWM8A04"]

FAMILY_PWM8A04_KEY: Final = "pwm8a04"

#: The PWM8A04 line: two FC03 blocks (frequencies and duty cycles), one settings
#: window, an address that applies immediately, 1 ms delay steps and a reset by
#: writing zero into 0x00FB. The parity register of this device maps odd to 2 and
#: even to 1, the reverse of the manual. The family has no Product ID and keeps no
#: setpoints: frequency and duty cycle are lost when the power goes away.
FAMILY_PWM8A04: Final = DeviceFamily(
    key=FAMILY_PWM8A04_KEY,
    name="PWM8A04",
    build=build,
    min_address=1,
    max_address=MAX_ADDRESS,
    baudrates=(1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200),
    baudrate_codes=MappingProxyType(
        {
            1200: 0,
            2400: 1,
            4800: 2,
            9600: 3,
            19200: 4,
            38400: 5,
            57600: 6,
            115200: 7,
        }
    ),
    parity_codes=MappingProxyType({"N": 0, "E": 1, "O": 2}),
    bus_delay_step_ms=1,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
    address_writable=True,
    address_applies_immediately=True,
    has_product_id=False,
    reset_style=ResetStyle.FRAME,
    setpoints_volatile=True,
)
