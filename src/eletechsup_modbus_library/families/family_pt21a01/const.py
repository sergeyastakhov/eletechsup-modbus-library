"""Facts of this family: the answer-delay step and limit."""

from __future__ import annotations

from enum import IntEnum
from typing import Final

FAMILY_KEY: Final = "pt21a01"

#: The answer-delay register counts steps of this many milliseconds.
RETURN_TIME_STEP_MS: Final = 1

#: The family's own limit in steps; a value above it is refused before a frame.
MAX_RETURN_TIME_STEPS: Final = 1000


class TemperatureUnit(IntEnum):
    """Unit the PT21A01 and PT22B01 report temperature in."""

    CELSIUS = 0
    FAHRENHEIT = 1
