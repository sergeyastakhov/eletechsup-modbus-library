"""Declarative register map of the N4VIA02 family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register, repeating_group

from eletechsup_modbus_library.const import (
    MAX_AUTO_REPORT_SECONDS,
    MAX_MODBUS_ADDRESS,
    MAX_WORD,
    SETTINGS_ADDRESS,
    SETTINGS_BAUDRATE,
    SETTINGS_FACTORY_RESET,
    SETTINGS_PARITY,
    SETTINGS_RETURN_TIME,
)
from eletechsup_modbus_library.values import register_word

HOLDING_CURRENT_START = 0x0000
HOLDING_VOLTAGE_START = 0x0020
HOLDING_CURRENT_CORRECTION_START = 0x0040
HOLDING_VOLTAGE_CORRECTION_START = 0x0060
HOLDING_SERVICE_START = 0x00A0
HOLDING_SERVICE_END = 0x00A3
AUTO_REPORT_REGISTER = 0x00FA
WINDOW_START = AUTO_REPORT_REGISTER
WINDOW_END = SETTINGS_PARITY


def _auto_report(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _return_time(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _address(value: Any) -> int:
    return register_word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=7)


def _parity_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return register_word(value, minimum=0, maximum=0)


def _correction(value: Any) -> int:
    """Accept any 16-bit word: protecting the channel is the caller's decision."""
    return register_word(value, minimum=0, maximum=MAX_WORD)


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


class N4VIA02ServiceWord(Component):
    """One word of the undocumented service block."""

    value = raw_register(HOLDING_SERVICE_START)


class N4VIA02Service(Component):
    """The undocumented block 0x00A0-0x00A3, read only on demand."""

    register_ranges = ((HOLDING_SERVICE_START, HOLDING_SERVICE_END),)

    words = repeating_group(4, N4VIA02ServiceWord, stride=1)


class N4VIA02Settings(Component):
    """The settings block 0x00FA-0x00FF, read as one request."""

    register_ranges = ((WINDOW_START, WINDOW_END),)

    auto_report = raw_register(AUTO_REPORT_REGISTER, writable=_auto_report)
    factory_reset = raw_register(SETTINGS_FACTORY_RESET, writable=_reset)
    return_time = raw_register(SETTINGS_RETURN_TIME, writable=_return_time)
    address = raw_register(SETTINGS_ADDRESS, writable=_address)
    baudrate_code = raw_register(SETTINGS_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(SETTINGS_PARITY, writable=_parity_code)


__all__ = [
    "N4VIA02Corrections",
    "N4VIA02Measurements",
    "N4VIA02Service",
    "N4VIA02ServiceWord",
    "N4VIA02Settings",
]
