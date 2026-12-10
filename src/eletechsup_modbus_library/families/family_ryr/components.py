"""Declarative register map of the RYR family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register

from eletechsup_modbus_library.const import (
    HOLDING_ADDRESS,
    HOLDING_BAUDRATE,
    HOLDING_FACTORY_RESET,
    HOLDING_OUTPUTS,
    HOLDING_PARITY,
    HOLDING_RETURN_TIME,
)

from .constants import (
    RYR_MAX_RETURN_TIME_STEPS,
    RYR_OUTPUTS_HIGH,
    RYR_SETTINGS_COUNT,
    RYR_SETTINGS_START,
)

__all__ = ["RYRSettings", "RYRState16", "RYRState32"]


def _word(value: Any, *, minimum: int, maximum: int) -> int:
    """Coerce a register value, rejecting anything outside ``minimum..maximum``."""
    if isinstance(value, bool) or not isinstance(value, int):
        message = f"expected an integer register value, got {value!r}"
        raise ValueError(message)
    if not minimum <= value <= maximum:
        message = f"value {value} is outside {minimum}..{maximum}"
        raise ValueError(message)
    return value


def _reset(value: Any) -> int:
    return _word(value, minimum=0, maximum=0)


def _return_time(value: Any) -> int:
    return _word(value, minimum=0, maximum=RYR_MAX_RETURN_TIME_STEPS)


def _parity_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=2)


class RYRState16(Component):
    """The relay mask of a model with up to sixteen channels."""

    register_ranges = ((HOLDING_OUTPUTS, HOLDING_OUTPUTS),)

    outputs = raw_register(HOLDING_OUTPUTS)


class RYRState32(Component):
    """Both relay masks of a model with more than sixteen channels."""

    register_ranges = ((HOLDING_OUTPUTS, RYR_OUTPUTS_HIGH),)

    outputs = raw_register(HOLDING_OUTPUTS)
    outputs_hi = raw_register(RYR_OUTPUTS_HIGH)


class RYRSettings(Component):
    """The settings block 0x00FB-0x00FF, read as one request.

    The address and the speed are set by DIP switches and are readable here but
    not writable: the device would echo a write and ignore it.
    """

    register_ranges = ((RYR_SETTINGS_START, RYR_SETTINGS_START + RYR_SETTINGS_COUNT - 1),)

    factory_reset = raw_register(HOLDING_FACTORY_RESET, writable=_reset)
    return_time = raw_register(HOLDING_RETURN_TIME, writable=_return_time)
    address = raw_register(HOLDING_ADDRESS)
    baudrate_code = raw_register(HOLDING_BAUDRATE)
    parity_code = raw_register(HOLDING_PARITY, writable=_parity_code)
