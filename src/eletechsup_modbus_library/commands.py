"""Family-independent control commands for digital outputs."""

from __future__ import annotations

from enum import StrEnum

__all__ = ["DOControlCommand"]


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
