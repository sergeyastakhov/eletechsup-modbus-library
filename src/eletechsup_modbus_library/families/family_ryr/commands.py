"""Mapping of the generic control commands to RYR register values."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.commands import ControlCommand

__all__ = ["CHANNEL_CODES", "GLOBAL_CODES"]


#: Commands written to a channel's command register.
CHANNEL_CODES: Final[dict[ControlCommand, int]] = {
    ControlCommand.ON: 0x0100,
    ControlCommand.OFF: 0x0200,
    ControlCommand.TOGGLE: 0x0300,
    ControlCommand.INTERLOCK: 0x0400,
    ControlCommand.MOMENTARY: 0x0500,
    ControlCommand.DELAY: 0x0600,
}

#: Commands written to the canonical channel 0.
GLOBAL_CODES: Final[dict[ControlCommand, int]] = {
    ControlCommand.ALL_ON: 0x0700,
    ControlCommand.ALL_OFF: 0x0800,
}
