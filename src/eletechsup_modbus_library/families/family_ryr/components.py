"""Declarative register map of the RYR family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register

from eletechsup_modbus_library.const import (
    MAX_WORD,
    OUTPUT_MASK_REGISTER,
    SETTINGS_ADDRESS,
    SETTINGS_BAUDRATE,
    SETTINGS_FACTORY_RESET,
    SETTINGS_PARITY,
    SETTINGS_RETURN_TIME,
)
from eletechsup_modbus_library.values import register_word

from .const import (
    RYR_OUTPUTS_HIGH,
    RYR_SETTINGS_COUNT,
    RYR_SETTINGS_START,
)

__all__ = ["RYRSettings", "RYRState16", "RYRState32"]


def _reset(value: Any) -> int:
    return register_word(value, minimum=0, maximum=0)


def _return_time(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _parity_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=2)


class RYRState16(Component):
    """The relay mask of a model with up to sixteen channels."""

    register_ranges = ((OUTPUT_MASK_REGISTER, OUTPUT_MASK_REGISTER),)

    outputs = raw_register(OUTPUT_MASK_REGISTER)


class RYRState32(Component):
    """Both relay masks of a model with more than sixteen channels."""

    register_ranges = ((OUTPUT_MASK_REGISTER, RYR_OUTPUTS_HIGH),)

    outputs = raw_register(OUTPUT_MASK_REGISTER)
    outputs_hi = raw_register(RYR_OUTPUTS_HIGH)


class RYRSettings(Component):
    """The settings block 0x00FB-0x00FF, read as one request.

    The address and the speed are set by DIP switches and are readable here but
    not writable: the device would echo a write and ignore it.
    """

    register_ranges = ((RYR_SETTINGS_START, RYR_SETTINGS_START + RYR_SETTINGS_COUNT - 1),)

    factory_reset = raw_register(SETTINGS_FACTORY_RESET, writable=_reset)
    return_time = raw_register(SETTINGS_RETURN_TIME, writable=_return_time)
    address = raw_register(SETTINGS_ADDRESS)
    baudrate_code = raw_register(SETTINGS_BAUDRATE)
    parity_code = raw_register(SETTINGS_PARITY, writable=_parity_code)
