"""The 25IO family: 8, 16 and 32 inputs and field outputs with two command sets."""

from __future__ import annotations

from .blocks import CommandSet, DualCommandSetDigitalBlock, IO25SettingsBlock
from .components import CoilSetState, CommandSetState, IO25Settings
from .family import FAMILY_25IO
from .layout import build
from .profiles import PROFILES

__all__ = [
    "FAMILY_25IO",
    "PROFILES",
    "CoilSetState",
    "CommandSet",
    "CommandSetState",
    "DualCommandSetDigitalBlock",
    "IO25Settings",
    "IO25SettingsBlock",
    "build",
]
