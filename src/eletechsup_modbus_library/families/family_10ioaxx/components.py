"""Declarative register map of the 10IOAXX family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register

from eletechsup_modbus_library.const import (
    HOLDING_ADDRESS,
    HOLDING_AUTO_REPORT,
    HOLDING_BAUDRATE,
    HOLDING_FACTORY_RESET,
    HOLDING_INPUTS,
    HOLDING_OUTPUTS,
    HOLDING_PARITY,
    HOLDING_PRODUCT_ID,
    HOLDING_RELATION,
    HOLDING_RETURN_TIME,
    HOLDING_SETTINGS_COUNT,
    HOLDING_SETTINGS_START,
    MAX_AUTO_REPORT_SECONDS,
    MAX_MODBUS_ADDRESS,
    MAX_RETURN_TIME_STEPS,
)

WORD_MAX = 0xFFFF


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


def _relation(value: Any) -> int:
    return _word(value, minimum=0, maximum=5)


def _return_time(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_RETURN_TIME_STEPS)


def _address(value: Any) -> int:
    """The address register holds one byte; a family narrows the valid range."""
    return _word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=7)


def _parity_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return _word(value, minimum=0, maximum=0)


def _output_mask(value: Any) -> int:
    """Accept any 16-bit word; the model decides how many bits it owns."""
    return _word(value, minimum=0, maximum=WORD_MAX)


class IOAXXState(Component):
    """Input and output masks: two single-register reads."""

    register_ranges = (
        (HOLDING_OUTPUTS, HOLDING_OUTPUTS),
        (HOLDING_INPUTS, HOLDING_INPUTS),
    )

    outputs = raw_register(HOLDING_OUTPUTS)
    inputs = raw_register(HOLDING_INPUTS)


class IOAXXSettings(Component):
    """The settings block 0x00F7-0x00FF, read as one request."""

    register_ranges = (
        (HOLDING_SETTINGS_START, HOLDING_SETTINGS_START + HOLDING_SETTINGS_COUNT - 1),
    )

    product_id = raw_register(HOLDING_PRODUCT_ID)
    auto_report = raw_register(HOLDING_AUTO_REPORT, writable=_auto_report)
    relation = raw_register(HOLDING_RELATION, writable=_relation)
    factory_reset = raw_register(HOLDING_FACTORY_RESET, writable=_reset)
    return_time = raw_register(HOLDING_RETURN_TIME, writable=_return_time)
    address = raw_register(HOLDING_ADDRESS, writable=_address)
    baudrate_code = raw_register(HOLDING_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(HOLDING_PARITY, writable=_parity_code)


class IOAXXOutputMask(Component):
    """The output mask written as a whole word instead of one coil."""

    register_ranges = ((HOLDING_OUTPUTS, HOLDING_OUTPUTS),)

    mask = raw_register(HOLDING_OUTPUTS, writable=_output_mask)


__all__ = ["IOAXXOutputMask", "IOAXXSettings", "IOAXXState"]
