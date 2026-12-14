"""Declarative register map of the 25IO family: masks, settings and commands."""

from __future__ import annotations

from typing import Any, Final

from modbus_connection.model import Component, raw_register

from eletechsup_modbus_library.const import (
    MAX_AUTO_REPORT_SECONDS,
    MAX_MODBUS_ADDRESS,
    MAX_WORD,
    SETTINGS_ADDRESS,
    SETTINGS_BAUDRATE,
    SETTINGS_FACTORY_RESET,
    SETTINGS_PARITY,
    SETTINGS_PRODUCT_ID,
    SETTINGS_RETURN_TIME,
)
from eletechsup_modbus_library.values import register_word

from .const import AUTO_REPORT_REGISTER, RELATION_REGISTER, WINDOW_COUNT, WINDOW_START

#: Output and input masks of the command set (M0 open).
COMMAND_SET_OUTPUTS: Final = 0x0070
COMMAND_SET_INPUTS: Final = 0x00C0

#: Output and input masks of the coil set (M0 shorted).
COIL_SET_OUTPUTS: Final = 0x0080
COIL_SET_INPUTS: Final = 0x0090

#: Per-channel input registers of the command set, one word per channel.
COMMAND_SET_INPUT_REGS: Final = (0x0080, 0x009F)

#: Command registers of the command set, one word per channel.
COMMAND_REGISTERS: Final = (0x0000, 0x001F)


def _auto_report(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _relation(value: Any) -> int:
    return register_word(value, minimum=0, maximum=5)


def _return_time(value: Any) -> int:
    """The register counts milliseconds; a value above 255 reads back as a byte."""
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _address(value: Any) -> int:
    """The address register holds one byte; the family narrows the valid range."""
    return register_word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=7)


def _parity_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return register_word(value, minimum=0, maximum=0)


class CommandSetState(Component):
    """Masks of the command set: outputs in 0x0070, inputs in 0x00C0."""

    register_ranges = (
        (COMMAND_SET_OUTPUTS, COMMAND_SET_OUTPUTS + 1),
        (COMMAND_SET_INPUTS, COMMAND_SET_INPUTS + 1),
    )

    outputs = raw_register(COMMAND_SET_OUTPUTS)
    outputs_hi = raw_register(COMMAND_SET_OUTPUTS + 1)
    inputs = raw_register(COMMAND_SET_INPUTS)
    inputs_hi = raw_register(COMMAND_SET_INPUTS + 1)


class CoilSetState(Component):
    """Masks of the coil set: outputs in 0x0080, inputs in 0x0090."""

    register_ranges = (
        (COIL_SET_OUTPUTS, COIL_SET_OUTPUTS + 1),
        (COIL_SET_INPUTS, COIL_SET_INPUTS + 1),
    )

    outputs = raw_register(COIL_SET_OUTPUTS)
    outputs_hi = raw_register(COIL_SET_OUTPUTS + 1)
    inputs = raw_register(COIL_SET_INPUTS)
    inputs_hi = raw_register(COIL_SET_INPUTS + 1)


class IO25Settings(Component):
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


__all__ = [
    "COIL_SET_INPUTS",
    "COIL_SET_OUTPUTS",
    "COMMAND_REGISTERS",
    "COMMAND_SET_INPUTS",
    "COMMAND_SET_INPUT_REGS",
    "COMMAND_SET_OUTPUTS",
    "CoilSetState",
    "CommandSetState",
    "IO25Settings",
]
