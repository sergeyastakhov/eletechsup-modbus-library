"""The N4AIA family: 8, 16 or 24 analog inputs on RS485."""

from __future__ import annotations

from .components import (
    N4AIAAnalog08,
    N4AIAAnalog16,
    N4AIAAnalog24,
    N4AIAChannel,
    N4AIACorrection,
    N4AIACorrections08,
    N4AIACorrections16,
    N4AIACorrections24,
    N4AIASettings,
)
from .family import FAMILY_N4AIA
from .layout import N4AIALayout
from .profiles import PROFILES

__all__ = [
    "FAMILY_N4AIA",
    "PROFILES",
    "N4AIAAnalog08",
    "N4AIAAnalog16",
    "N4AIAAnalog24",
    "N4AIAChannel",
    "N4AIACorrection",
    "N4AIACorrections08",
    "N4AIACorrections16",
    "N4AIACorrections24",
    "N4AIALayout",
    "N4AIASettings",
]
