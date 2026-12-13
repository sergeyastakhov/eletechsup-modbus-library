"""The PTDNC04 family: four PT100/PT1000 channels."""

from __future__ import annotations

from .blocks import PTDNC04SettingsBlock
from .components import PTDNC04Corrections, PTDNC04Measurements, PTDNC04Settings
from .family import FAMILY_PTDNC04
from .layout import build
from .profiles import PROFILES

__all__ = [
    "FAMILY_PTDNC04",
    "PROFILES",
    "PTDNC04Corrections",
    "PTDNC04Measurements",
    "PTDNC04Settings",
    "PTDNC04SettingsBlock",
    "build",
]
