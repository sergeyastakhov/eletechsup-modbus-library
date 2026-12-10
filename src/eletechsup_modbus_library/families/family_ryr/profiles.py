"""Model profiles of the RYR family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import DeviceProfile

from .family import FAMILY_RYR

__all__ = ["PROFILES"]


PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_RYR,
        model="RYR404A",
        name="RYR404A 4-channel RS485 relay module",
        digital_inputs=0,
        digital_outputs=4,
    ),
    DeviceProfile(
        family=FAMILY_RYR,
        model="RYR408B",
        name="RYR408B 8-channel RS485 relay module",
        digital_inputs=0,
        digital_outputs=8,
    ),
    DeviceProfile(
        family=FAMILY_RYR,
        model="RYR416C",
        name="RYR416C 16-channel RS485 relay module",
        digital_inputs=0,
        digital_outputs=16,
    ),
    DeviceProfile(
        family=FAMILY_RYR,
        model="RYR432D",
        # The 32-channel profile is documented but has not been on the bench.
        name="RYR432D 32-channel RS485 relay module (documented, not bench-verified)",
        digital_inputs=0,
        digital_outputs=32,
    ),
)
