"""Family-independent control commands for digital outputs."""

from __future__ import annotations

from enum import StrEnum
from typing import Final

__all__ = ["COMMAND_REGISTER_CODES", "DOControlCommand"]


class DOControlCommand(StrEnum):
    """A digital-output command the caller asks for, independent of wire codes.

    A family maps these names to its own command values. The names are
    functional, not copies of a manufacturer's table: on RYR, for example,
    ``ON`` is the value the document calls "Open".

    ``ALL_ON`` and ``ALL_OFF`` are documented for channel 1 (one-based; register
    0 in this API) but affect every output of the device. The API writes the
    command to the channel the caller passes, so the caller decides which
    register carries it.
    """

    ON = "on"
    OFF = "off"
    TOGGLE = "toggle"
    INTERLOCK = "interlock"
    MOMENTARY = "momentary"
    DELAY = "delay"
    ALL_ON = "all_on"
    ALL_OFF = "all_off"


#: Wire codes shared by the families whose outputs are switched by a command
#: register: RYR and the 25IO command set. A delayed command carries its seconds
#: in the low byte, so ``DELAY`` is written as ``0x0600 | seconds``.
COMMAND_REGISTER_CODES: Final[dict[DOControlCommand, int]] = {
    DOControlCommand.ON: 0x0100,
    DOControlCommand.OFF: 0x0200,
    DOControlCommand.TOGGLE: 0x0300,
    DOControlCommand.INTERLOCK: 0x0400,
    DOControlCommand.MOMENTARY: 0x0500,
    DOControlCommand.DELAY: 0x0600,
    DOControlCommand.ALL_ON: 0x0700,
    DOControlCommand.ALL_OFF: 0x0800,
}
