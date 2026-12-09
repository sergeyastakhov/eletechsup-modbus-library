"""Declarative register map of the N4VIA02 family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register

from eletechsup_modbus_library.const import MAX_AUTO_REPORT_SECONDS, MAX_MODBUS_ADDRESS

WORD_MAX = 0xFFFF

HOLDING_CURRENT_START = 0x0000
HOLDING_VOLTAGE_START = 0x0020
HOLDING_CURRENT_CORRECTION_START = 0x0040
HOLDING_VOLTAGE_CORRECTION_START = 0x0060
HOLDING_SERVICE_START = 0x00A0
HOLDING_SERVICE_END = 0x00A3
HOLDING_AUTO_REPORT = 0x00FA
HOLDING_FACTORY_RESET = 0x00FB
HOLDING_RETURN_TIME = 0x00FC
HOLDING_ADDRESS = 0x00FD
HOLDING_BAUDRATE = 0x00FE
HOLDING_PARITY = 0x00FF
HOLDING_SETTINGS_START = HOLDING_AUTO_REPORT
HOLDING_SETTINGS_END = HOLDING_PARITY

#: The family keeps the answer delay in milliseconds, one step per millisecond.
MAX_RETURN_TIME_MS = 1000


def _word(value: Any, *, minimum: int, maximum: int) -> int:
    """Coerce a register value, rejecting anything outside ``minimum..maximum``."""
    if isinstance(value, bool) or not isinstance(value, int):
        message = f"expected an integer register value, got {value!r}"
        raise ValueError(message)
    if not minimum <= value <= maximum:
        message = f"value {value} is outside {minimum}..{maximum}"
        raise ValueError(message)
    return value


def _auto_report(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _return_time(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_RETURN_TIME_MS)


def _address(value: Any) -> int:
    return _word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=7)


def _parity_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return _word(value, minimum=0, maximum=0)


def _correction(value: Any) -> int:
    """Reject the two calibration values that destroy the channel."""
    if value in (0, WORD_MAX):
        message = (
            "calibration 0 zeroes the channel and 65535 drives its slope to infinity; "
            "neither can be recovered without a reference"
        )
        raise ValueError(message)
    return _word(value, minimum=1, maximum=WORD_MAX - 1)


class N4VIA02Measurements(Component):
    """Two currents and two voltages in two blocks that cannot be joined."""

    register_ranges = (
        (HOLDING_CURRENT_START, HOLDING_CURRENT_START + 1),
        (HOLDING_VOLTAGE_START, HOLDING_VOLTAGE_START + 1),
    )

    current_1 = raw_register(HOLDING_CURRENT_START)
    current_2 = raw_register(HOLDING_CURRENT_START + 1)
    voltage_1 = raw_register(HOLDING_VOLTAGE_START)
    voltage_2 = raw_register(HOLDING_VOLTAGE_START + 1)


class N4VIA02Corrections(Component):
    """Absolute, write-only calibration words for both quantities."""

    register_ranges = (
        (HOLDING_CURRENT_CORRECTION_START, HOLDING_CURRENT_CORRECTION_START + 1),
        (HOLDING_VOLTAGE_CORRECTION_START, HOLDING_VOLTAGE_CORRECTION_START + 1),
    )

    current_1 = raw_register(HOLDING_CURRENT_CORRECTION_START, writable=_correction)
    current_2 = raw_register(HOLDING_CURRENT_CORRECTION_START + 1, writable=_correction)
    voltage_1 = raw_register(HOLDING_VOLTAGE_CORRECTION_START, writable=_correction)
    voltage_2 = raw_register(HOLDING_VOLTAGE_CORRECTION_START + 1, writable=_correction)


class N4VIA02Service(Component):
    """The undocumented block 0x00A0-0x00A3, read only on demand."""

    register_ranges = ((HOLDING_SERVICE_START, HOLDING_SERVICE_END),)

    word_a0 = raw_register(HOLDING_SERVICE_START)
    word_a1 = raw_register(HOLDING_SERVICE_START + 1)
    word_a2 = raw_register(HOLDING_SERVICE_START + 2)
    word_a3 = raw_register(HOLDING_SERVICE_START + 3)


class N4VIA02Settings(Component):
    """The settings block 0x00FA-0x00FF, read as one request."""

    register_ranges = ((HOLDING_SETTINGS_START, HOLDING_SETTINGS_END),)

    auto_report = raw_register(HOLDING_AUTO_REPORT, writable=_auto_report)
    factory_reset = raw_register(HOLDING_FACTORY_RESET, writable=_reset)
    return_time = raw_register(HOLDING_RETURN_TIME, writable=_return_time)
    address = raw_register(HOLDING_ADDRESS, writable=_address)
    baudrate_code = raw_register(HOLDING_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(HOLDING_PARITY, writable=_parity_code)


__all__ = [
    "N4VIA02Corrections",
    "N4VIA02Measurements",
    "N4VIA02Service",
    "N4VIA02Settings",
]
