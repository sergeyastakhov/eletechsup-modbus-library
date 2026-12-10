"""Family-independent control commands for the device API."""

from __future__ import annotations

from enum import StrEnum

__all__ = ["ControlCommand"]


class ControlCommand(StrEnum):
    """A command the caller asks for, independent of any family's wire code.

    A family maps these names to its own command values. The names are
    functional, not copies of a manufacturer's table: on RYR, for example,
    ``ON`` is the value the document calls "Open".
    """

    ON = "on"
    OFF = "off"
    TOGGLE = "toggle"
    INTERLOCK = "interlock"
    MOMENTARY = "momentary"
    DELAY = "delay"
    ALL_ON = "all_on"
    ALL_OFF = "all_off"
