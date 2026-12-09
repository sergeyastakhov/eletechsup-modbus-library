"""Description of the 10IOAXX family: N inputs and N relays on RS485."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.const import FAMILY_10IOAXX_KEY, MAX_RETURN_TIME_STEPS
from eletechsup_modbus_library.families.base import DeviceFamily

from .layout import IOAXXLayout

__all__ = ["FAMILY_10IOAXX"]


#: The 10IOAXX line: mask registers, DIP-switch address, 1 ms return-time step.
#: The 0..255 delay range is the one the live modules showed, not the 0..25 the
#: manufacturer's document promises.
FAMILY_10IOAXX: Final = DeviceFamily(
    key=FAMILY_10IOAXX_KEY,
    name="10IOAXX",
    layout=IOAXXLayout,
    # 0 is the Modbus broadcast: the live module answers to it, but the family
    # declares 1..63 for callers, which must not bind a unit to 0.
    min_address=1,
    max_address=63,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
)
