"""The PWM8A04 family: three PWM channels with frequency and duty cycle."""

from __future__ import annotations

from .components import (
    PWM8A04Duties,
    PWM8A04Duty,
    PWM8A04Frequencies,
    PWM8A04Frequency,
    PWM8A04Settings,
)
from .family import FAMILY_PWM8A04
from .layout import build
from .profiles import PROFILES

__all__ = [
    "FAMILY_PWM8A04",
    "PROFILES",
    "PWM8A04Duties",
    "PWM8A04Duty",
    "PWM8A04Frequencies",
    "PWM8A04Frequency",
    "PWM8A04Settings",
    "build",
]
