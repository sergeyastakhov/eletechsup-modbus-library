"""Declarative register map of the PT21A01 family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register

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

HOLDING_TEMPERATURE = 0x0000
HOLDING_RESISTANCE = 0x0020
HOLDING_TEMPERATURE_CORRECTION = 0x0040
HOLDING_RESISTANCE_CORRECTION = 0x0060
HOLDING_TEMPERATURE_UNIT = 0x00F9
AUTO_REPORT_REGISTER = 0x00FA
WINDOW_START = HOLDING_TEMPERATURE_UNIT
WINDOW_END = SETTINGS_PARITY


def _unit(value: Any) -> int:
    return register_word(value, minimum=0, maximum=1)


def _auto_report(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _return_time(value: Any) -> int:
    return register_word(value, minimum=0, maximum=1000)


def _address(value: Any) -> int:
    return register_word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=8)


def _parity_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return register_word(value, minimum=0, maximum=0)


def _correction(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


class PT21A01Measurements(Component):
    """Temperature and resistance words, each read on its own."""

    register_ranges = (
        (HOLDING_TEMPERATURE, HOLDING_TEMPERATURE),
        (HOLDING_RESISTANCE, HOLDING_RESISTANCE),
    )

    t = raw_register(HOLDING_TEMPERATURE)
    r = raw_register(HOLDING_RESISTANCE)


class PT21A01Corrections(Component):
    """Absolute, write-only corrections for temperature and resistance."""

    register_ranges = (
        (HOLDING_TEMPERATURE_CORRECTION, HOLDING_TEMPERATURE_CORRECTION),
        (HOLDING_RESISTANCE_CORRECTION, HOLDING_RESISTANCE_CORRECTION),
    )

    t = raw_register(HOLDING_TEMPERATURE_CORRECTION, writable=_correction)
    r = raw_register(HOLDING_RESISTANCE_CORRECTION, writable=_correction)


class PT21A01Settings(Component):
    """The settings block 0x00F9-0x00FF, read as one request."""

    register_ranges = ((WINDOW_START, WINDOW_END),)

    temperature_unit = raw_register(HOLDING_TEMPERATURE_UNIT, writable=_unit)
    auto_report = raw_register(AUTO_REPORT_REGISTER, writable=_auto_report)
    factory_reset = raw_register(SETTINGS_FACTORY_RESET, writable=_reset)
    return_time = raw_register(SETTINGS_RETURN_TIME, writable=_return_time)
    address = raw_register(SETTINGS_ADDRESS, writable=_address)
    baudrate_code = raw_register(SETTINGS_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(SETTINGS_PARITY, writable=_parity_code)


__all__ = ["PT21A01Corrections", "PT21A01Measurements", "PT21A01Settings"]
