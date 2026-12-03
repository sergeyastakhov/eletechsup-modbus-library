"""The 10IOAXX family: N opto-isolated inputs and N relays on RS485."""

from __future__ import annotations

from .components import IOAXXOutputMask, IOAXXSettings, IOAXXState
from .family import FAMILY_10IOAXX
from .layout import IOAXXLayout
from .profiles import PROFILES

__all__ = [
    "FAMILY_10IOAXX",
    "PROFILES",
    "IOAXXLayout",
    "IOAXXOutputMask",
    "IOAXXSettings",
    "IOAXXState",
]
