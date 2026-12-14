"""Model profiles of the 25IO family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import DeviceProfile

from .family import FAMILY_25IO

__all__ = ["PROFILES"]

#: One profile per channel count; the letter marks the board size, the Product ID
#: is the model number without the letter.
PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_25IO,
        model="25IOA08",
        name="25IOA08 8-in / 8-out RS485 IO controller",
        digital_inputs=8,
        digital_outputs=8,
        product_ids=(2508,),
    ),
    DeviceProfile(
        family=FAMILY_25IO,
        model="25IOB16",
        name="25IOB16 16-in / 16-out RS485 IO controller",
        digital_inputs=16,
        digital_outputs=16,
        product_ids=(2516,),
    ),
    DeviceProfile(
        family=FAMILY_25IO,
        model="25IOC32",
        name="25IOC32 32-in / 32-out RS485 IO controller",
        digital_inputs=32,
        digital_outputs=32,
        product_ids=(2532,),
    ),
)
