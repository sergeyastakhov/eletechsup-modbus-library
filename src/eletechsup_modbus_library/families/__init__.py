"""Family packages: one subpackage per product line."""

from __future__ import annotations

from .base import DeviceFamily

__all__ = [
    "FAMILY_10IOAXX",
    "FAMILY_25IO",
    "FAMILY_N4AIA",
    "FAMILY_N4DAC02",
    "FAMILY_N4VIA02",
    "FAMILY_N43VD04",
    "FAMILY_PT21A01",
    "FAMILY_PTA9B01",
    "FAMILY_PTA9B01_CLONE",
    "FAMILY_PTDNC04",
    "FAMILY_PWM8A04",
    "FAMILY_R4D7G04",
    "FAMILY_RYR",
    "DeviceFamily",
]


def __getattr__(name: str) -> object:  # noqa: C901, PLR0911, PLR0912
    """Load a family description on first use, avoiding an import cycle."""
    if name == "FAMILY_25IO":
        from .family_25io import FAMILY_25IO  # noqa: PLC0415

        return FAMILY_25IO
    if name == "FAMILY_10IOAXX":
        from .family_10ioaxx import FAMILY_10IOAXX  # noqa: PLC0415

        return FAMILY_10IOAXX
    if name == "FAMILY_N4AIA":
        from .family_n4aia import FAMILY_N4AIA  # noqa: PLC0415

        return FAMILY_N4AIA
    if name == "FAMILY_N4DAC02":
        from .family_n4dac02 import FAMILY_N4DAC02  # noqa: PLC0415

        return FAMILY_N4DAC02
    if name == "FAMILY_N43VD04":
        from .family_n43vd04 import FAMILY_N43VD04  # noqa: PLC0415

        return FAMILY_N43VD04
    if name == "FAMILY_N4VIA02":
        from .family_n4via02 import FAMILY_N4VIA02  # noqa: PLC0415

        return FAMILY_N4VIA02
    if name == "FAMILY_R4D7G04":
        from .family_r4d7g04 import FAMILY_R4D7G04  # noqa: PLC0415

        return FAMILY_R4D7G04
    if name == "FAMILY_RYR":
        from .family_ryr import FAMILY_RYR  # noqa: PLC0415

        return FAMILY_RYR
    if name == "FAMILY_PT21A01":
        from .family_pt21a01 import FAMILY_PT21A01  # noqa: PLC0415

        return FAMILY_PT21A01
    if name == "FAMILY_PTDNC04":
        from .family_ptdnc04 import FAMILY_PTDNC04  # noqa: PLC0415

        return FAMILY_PTDNC04
    if name == "FAMILY_PWM8A04":
        from .family_pwm8a04 import FAMILY_PWM8A04  # noqa: PLC0415

        return FAMILY_PWM8A04
    if name == "FAMILY_PTA9B01":
        from .family_pta9b01 import FAMILY_PTA9B01  # noqa: PLC0415

        return FAMILY_PTA9B01
    if name == "FAMILY_PTA9B01_CLONE":
        from .family_pta9b01_clone import FAMILY_PTA9B01_CLONE  # noqa: PLC0415

        return FAMILY_PTA9B01_CLONE
    message = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(message)
