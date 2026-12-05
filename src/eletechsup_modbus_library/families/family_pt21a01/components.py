"""Declarative register map of the PT21A01 family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register

from eletechsup_modbus_library.const import MAX_AUTO_REPORT_SECONDS, MAX_MODBUS_ADDRESS

WORD_MAX = 0xFFFF

HOLDING_TEMPERATURE = 0x0000
HOLDING_RESISTANCE = 0x0020
HOLDING_TEMPERATURE_CORRECTION = 0x0040
HOLDING_RESISTANCE_CORRECTION = 0x0060
HOLDING_TEMPERATURE_UNIT = 0x00F9
HOLDING_AUTO_REPORT = 0x00FA
HOLDING_FACTORY_RESET = 0x00FB
HOLDING_RETURN_TIME = 0x00FC
HOLDING_ADDRESS = 0x00FD
HOLDING_BAUDRATE = 0x00FE
HOLDING_PARITY = 0x00FF
HOLDING_SETTINGS_START = HOLDING_TEMPERATURE_UNIT
HOLDING_SETTINGS_END = HOLDING_PARITY


def _word(value: Any, *, minimum: int, maximum: int) -> int:
    """Coerce a register value, rejecting anything outside ``minimum..maximum``."""
    if isinstance(value, bool) or not isinstance(value, int):
        message = f"expected an integer register value, got {value!r}"
        raise ValueError(message)
    if not minimum <= value <= maximum:
        message = f"value {value} is outside {minimum}..{maximum}"
        raise ValueError(message)
    return value


def _unit(value: Any) -> int:
    return _word(value, minimum=0, maximum=1)


def _auto_report(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _return_time(value: Any) -> int:
    return _word(value, minimum=0, maximum=1000)


def _address(value: Any) -> int:
    return _word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=8)


def _parity_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return _word(value, minimum=0, maximum=0)


def _correction(value: Any) -> int:
    return _word(value, minimum=0, maximum=WORD_MAX)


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

    register_ranges = ((HOLDING_SETTINGS_START, HOLDING_SETTINGS_END),)

    temperature_unit = raw_register(HOLDING_TEMPERATURE_UNIT, writable=_unit)
    auto_report = raw_register(HOLDING_AUTO_REPORT, writable=_auto_report)
    factory_reset = raw_register(HOLDING_FACTORY_RESET, writable=_reset)
    return_time = raw_register(HOLDING_RETURN_TIME, writable=_return_time)
    address = raw_register(HOLDING_ADDRESS, writable=_address)
    baudrate_code = raw_register(HOLDING_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(HOLDING_PARITY, writable=_parity_code)


__all__ = ["PT21A01Corrections", "PT21A01Measurements", "PT21A01Settings"]
