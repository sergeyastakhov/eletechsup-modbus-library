"""The 10IOAXX family: N opto-isolated inputs and N relays on RS485."""

from __future__ import annotations

from .blocks import IOAXXSettingsBlock
from .components import IOAXXSettings, IOAXXState
from .family import FAMILY_10IOAXX
from .layout import build
from .profiles import PROFILES

__all__ = [
    "FAMILY_10IOAXX",
    "PROFILES",
    "IOAXXSettings",
    "IOAXXSettingsBlock",
    "IOAXXState",
    "build",
]
