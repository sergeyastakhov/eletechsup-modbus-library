"""Mapping of the generic digital-output commands to RYR register values."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.commands import DOControlCommand

__all__ = ["COMMAND_CODES"]


#: Every command is written to the register of the channel the caller chose.
#: The global commands are documented for channel 1 but work from any channel.
COMMAND_CODES: Final[dict[DOControlCommand, int]] = {
    DOControlCommand.ON: 0x0100,
    DOControlCommand.OFF: 0x0200,
    DOControlCommand.TOGGLE: 0x0300,
    DOControlCommand.INTERLOCK: 0x0400,
    DOControlCommand.MOMENTARY: 0x0500,
    DOControlCommand.DELAY: 0x0600,
    DOControlCommand.ALL_ON: 0x0700,
    DOControlCommand.ALL_OFF: 0x0800,
}
