"""The N4DAC02 family: two voltage outputs, read and written as setpoints."""

from __future__ import annotations

from .components import N4DAC02Coefficients, N4DAC02Outputs, N4DAC02Settings
from .family import FAMILY_N4DAC02
from .layout import build
from .profiles import PROFILES

__all__ = [
    "FAMILY_N4DAC02",
    "PROFILES",
    "N4DAC02Coefficients",
    "N4DAC02Outputs",
    "N4DAC02Settings",
    "build",
]
