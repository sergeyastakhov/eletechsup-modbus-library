"""Declarative register map of the PTA9B01 family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register

from eletechsup_modbus_library.const import MAX_AUTO_REPORT_SECONDS

WORD_MAX = 0xFFFF

HOLDING_START = 0x0000
HOLDING_TEMPERATURE = 0x0000
HOLDING_RESISTANCE = 0x0001
HOLDING_ADDRESS = 0x0002
HOLDING_BAUDRATE = 0x0003
HOLDING_TEMPERATURE_CORRECTION = 0x0004
HOLDING_RESISTANCE_CORRECTION = 0x0005
HOLDING_AUTO_REPORT = 0x0006
HOLDING_END = HOLDING_AUTO_REPORT


def _word(value: Any, *, minimum: int, maximum: int) -> int:
    """Coerce a register value, rejecting anything outside ``minimum..maximum``."""
    if isinstance(value, bool) or not isinstance(value, int):
        message = f"expected an integer register value, got {value!r}"
        raise ValueError(message)
    if not minimum <= value <= maximum:
        message = f"value {value} is outside {minimum}..{maximum}"
        raise ValueError(message)
    return value


def _address(value: Any) -> int:
    return _word(value, minimum=1, maximum=247)


def _baudrate_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=5)


def _auto_report(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _correction(value: Any) -> int:
    return _word(value, minimum=0, maximum=WORD_MAX)


class PTA9B01Block(Component):
    """The whole compact map 0x0000-0x0006, read as one request."""

    register_ranges = ((HOLDING_START, HOLDING_END),)

    t = raw_register(HOLDING_TEMPERATURE)
    r = raw_register(HOLDING_RESISTANCE)
    address = raw_register(HOLDING_ADDRESS, writable=_address)
    baudrate_code = raw_register(HOLDING_BAUDRATE, writable=_baudrate_code)
    t_correction = raw_register(HOLDING_TEMPERATURE_CORRECTION, writable=_correction)
    r_correction = raw_register(HOLDING_RESISTANCE_CORRECTION, writable=_correction)
    auto_report = raw_register(HOLDING_AUTO_REPORT, writable=_auto_report)


# The layout exposes the same block as measurements, settings and corrections:
# one request covers all of them.
PTA9B01Measurements = PTA9B01Block
PTA9B01Settings = PTA9B01Block
PTA9B01Corrections = PTA9B01Block

__all__ = [
    "PTA9B01Block",
    "PTA9B01Corrections",
    "PTA9B01Measurements",
    "PTA9B01Settings",
]
