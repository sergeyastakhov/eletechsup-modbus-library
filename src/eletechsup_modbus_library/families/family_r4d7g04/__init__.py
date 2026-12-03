"""The R4D7G04 family: four relays, two discrete inputs and three analog inputs."""

from __future__ import annotations

from .components import (
    R4D7G04AnalogInputs,
    R4D7G04Corrections,
    R4D7G04OutputMask,
    R4D7G04Settings,
    R4D7G04State,
)
from .family import FAMILY_R4D7G04
from .layout import R4D7G04Layout
from .profiles import PROFILES

__all__ = [
    "FAMILY_R4D7G04",
    "PROFILES",
    "R4D7G04AnalogInputs",
    "R4D7G04Corrections",
    "R4D7G04Layout",
    "R4D7G04OutputMask",
    "R4D7G04Settings",
    "R4D7G04State",
]
