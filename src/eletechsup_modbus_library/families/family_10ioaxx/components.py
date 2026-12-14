"""Declarative register map of the 10IOAXX family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register

from eletechsup_modbus_library.const import (
    INPUT_MASK_REGISTER,
    MAX_AUTO_REPORT_SECONDS,
    MAX_MODBUS_ADDRESS,
    MAX_WORD,
    OUTPUT_MASK_REGISTER,
    SETTINGS_ADDRESS,
    SETTINGS_BAUDRATE,
    SETTINGS_FACTORY_RESET,
    SETTINGS_PARITY,
    SETTINGS_PRODUCT_ID,
    SETTINGS_RETURN_TIME,
)
from eletechsup_modbus_library.values import register_word

from .const import AUTO_REPORT_REGISTER, RELATION_REGISTER, WINDOW_COUNT, WINDOW_START


def _auto_report(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _relation(value: Any) -> int:
    return register_word(value, minimum=0, maximum=5)


def _return_time(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _address(value: Any) -> int:
    """The address register holds one byte; a family narrows the valid range."""
    return register_word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=7)


def _parity_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return register_word(value, minimum=0, maximum=0)


def _output_mask(value: Any) -> int:
    """Accept any 16-bit word; the model decides how many bits it owns."""
    return register_word(value, minimum=0, maximum=MAX_WORD)


class IOAXXState(Component):
    """Input and output masks: two single-register reads."""

    register_ranges = (
        (OUTPUT_MASK_REGISTER, OUTPUT_MASK_REGISTER),
        (INPUT_MASK_REGISTER, INPUT_MASK_REGISTER),
    )

    outputs = raw_register(OUTPUT_MASK_REGISTER)
    inputs = raw_register(INPUT_MASK_REGISTER)


class IOAXXSettings(Component):
    """The settings block 0x00F7-0x00FF, read as one request."""

    register_ranges = ((WINDOW_START, WINDOW_START + WINDOW_COUNT - 1),)

    product_id = raw_register(SETTINGS_PRODUCT_ID)
    auto_report = raw_register(AUTO_REPORT_REGISTER, writable=_auto_report)
    relation = raw_register(RELATION_REGISTER, writable=_relation)
    factory_reset = raw_register(SETTINGS_FACTORY_RESET, writable=_reset)
    return_time = raw_register(SETTINGS_RETURN_TIME, writable=_return_time)
    address = raw_register(SETTINGS_ADDRESS, writable=_address)
    baudrate_code = raw_register(SETTINGS_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(SETTINGS_PARITY, writable=_parity_code)


__all__ = ["IOAXXSettings", "IOAXXState"]
