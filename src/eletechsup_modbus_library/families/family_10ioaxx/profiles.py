"""Model profiles of the 10IOAXX family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import DeviceProfile

from .family import FAMILY_10IOAXX

__all__ = ["PROFILES"]


PROFILES: Final[tuple[DeviceProfile, ...]] = tuple(
    DeviceProfile(
        family=FAMILY_10IOAXX,
        model=f"10IOA{channels:02d}",
        name=f"10IOA{channels:02d} {channels}-in / {channels}-out RS485 IO controller",
        digital_inputs=channels,
        digital_outputs=channels,
        product_ids=(1000 + channels,),
    )
    for channels in (1, 2, 4, 8, 12)
)
