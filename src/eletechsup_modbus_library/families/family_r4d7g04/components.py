"""Declarative register map of the R4D7G04 family."""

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

OUTPUT_MASK_REGISTER = 0x0080
INPUT_MASK_REGISTER = 0x0090
HOLDING_AUTO_REPORT_AI = 0x00F6
HOLDING_RESERVED_F7 = 0x00F7
HOLDING_AUTO_REPORT_DI = 0x00F8
HOLDING_RESERVED_F9 = 0x00F9
RELATION_REGISTER = 0x00FA
HOLDING_ANALOG_START = 0x00A0
HOLDING_ANALOG_END = 0x00A2
HOLDING_CORRECTION_START = 0x00C0
HOLDING_CORRECTION_END = 0x00C2
WINDOW_START = HOLDING_AUTO_REPORT_AI
WINDOW_END = SETTINGS_PARITY


def _auto_report(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _relation(value: Any) -> int:
    return register_word(value, minimum=0, maximum=5)


def _return_time(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _address(value: Any) -> int:
    return register_word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    """Accept 0-8: 8 is the factory reset, the public rate choice stops at 115200."""
    return register_word(value, minimum=0, maximum=8)


def _parity_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return register_word(value, minimum=0, maximum=0)


def _correction(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _output_mask(value: Any) -> int:
    """Accept any 16-bit word; the device rejects bits above the relay count."""
    return register_word(value, minimum=0, maximum=MAX_WORD)


class R4D7G04State(Component):
    """Relay and discrete-input masks: two single-register reads."""

    register_ranges = (
        (OUTPUT_MASK_REGISTER, OUTPUT_MASK_REGISTER),
        (INPUT_MASK_REGISTER, INPUT_MASK_REGISTER),
    )

    outputs = raw_register(OUTPUT_MASK_REGISTER)
    inputs = raw_register(INPUT_MASK_REGISTER)


class R4D7G04AnalogInputs(Component):
    """Three analog words: current on I1, voltage on V1 and V2."""

    register_ranges = ((HOLDING_ANALOG_START, HOLDING_ANALOG_END),)

    i1 = raw_register(HOLDING_ANALOG_START)
    v1 = raw_register(HOLDING_ANALOG_START + 1)
    v2 = raw_register(HOLDING_ANALOG_START + 2)


class R4D7G04Corrections(Component):
    """Per-channel correction coefficients, 1000 meaning one to one."""

    register_ranges = ((HOLDING_CORRECTION_START, HOLDING_CORRECTION_END),)

    i1 = raw_register(HOLDING_CORRECTION_START, writable=_correction)
    v1 = raw_register(HOLDING_CORRECTION_START + 1, writable=_correction)
    v2 = raw_register(HOLDING_CORRECTION_START + 2, writable=_correction)


class R4D7G04Settings(Component):
    """The settings block 0x00F6-0x00FF, read as one request."""

    register_ranges = ((WINDOW_START, WINDOW_END),)

    auto_report_ai = raw_register(HOLDING_AUTO_REPORT_AI, writable=_auto_report)
    reserved_f7 = raw_register(HOLDING_RESERVED_F7)
    auto_report_di = raw_register(HOLDING_AUTO_REPORT_DI, writable=_auto_report)
    reserved_f9 = raw_register(HOLDING_RESERVED_F9)
    relation = raw_register(RELATION_REGISTER, writable=_relation)
    factory_reset = raw_register(SETTINGS_FACTORY_RESET, writable=_reset)
    return_time = raw_register(SETTINGS_RETURN_TIME, writable=_return_time)
    address = raw_register(SETTINGS_ADDRESS, writable=_address)
    baudrate_code = raw_register(SETTINGS_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(SETTINGS_PARITY, writable=_parity_code)


__all__ = [
    "R4D7G04AnalogInputs",
    "R4D7G04Corrections",
    "R4D7G04Settings",
    "R4D7G04State",
]
