"""Channel and global commands of the RYR family."""

from __future__ import annotations

from enum import IntEnum
from typing import Final

__all__ = ["CHANNEL_COMMANDS", "GLOBAL_COMMANDS", "RYRCommand"]


class RYRCommand(IntEnum):
    """Functional names of the values written to a channel command register.

    The manufacturer's document calls the first two "Open" and "Close"; on the
    live modules Open turns the relay on and Close turns it off, so the API uses
    the functional names instead.
    """

    ON = 0x0100
    OFF = 0x0200
    TOGGLE = 0x0300
    INTERLOCK = 0x0400
    MOMENTARY = 0x0500
    DELAY = 0x0600
    ALL_ON = 0x0700
    ALL_OFF = 0x0800


#: Commands accepted by ``async_send_channel_command``.
CHANNEL_COMMANDS: Final[tuple[RYRCommand, ...]] = (
    RYRCommand.ON,
    RYRCommand.OFF,
    RYRCommand.TOGGLE,
    RYRCommand.INTERLOCK,
    RYRCommand.MOMENTARY,
    RYRCommand.DELAY,
)

#: Commands accepted by ``async_send_global_command``.
GLOBAL_COMMANDS: Final[tuple[RYRCommand, ...]] = (
    RYRCommand.ALL_ON,
    RYRCommand.ALL_OFF,
)
