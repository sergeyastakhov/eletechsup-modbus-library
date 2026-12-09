"""Declarative register map of the R4D7G04 family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register

from eletechsup_modbus_library.const import MAX_AUTO_REPORT_SECONDS, MAX_MODBUS_ADDRESS

WORD_MAX = 0xFFFF

HOLDING_OUTPUTS = 0x0080
HOLDING_INPUTS = 0x0090
HOLDING_AUTO_REPORT_AI = 0x00F6
HOLDING_RESERVED_F7 = 0x00F7
HOLDING_AUTO_REPORT_DI = 0x00F8
HOLDING_RESERVED_F9 = 0x00F9
HOLDING_RELATION = 0x00FA
HOLDING_FACTORY_RESET = 0x00FB
HOLDING_RETURN_TIME = 0x00FC
HOLDING_ADDRESS = 0x00FD
HOLDING_BAUDRATE = 0x00FE
HOLDING_PARITY = 0x00FF
HOLDING_ANALOG_START = 0x00A0
HOLDING_ANALOG_END = 0x00A2
HOLDING_CORRECTION_START = 0x00C0
HOLDING_CORRECTION_END = 0x00C2
HOLDING_SETTINGS_START = HOLDING_AUTO_REPORT_AI
HOLDING_SETTINGS_END = HOLDING_PARITY

#: The family stores its answer delay in 40 ms steps, and the register keeps 0..25.
MAX_RETURN_TIME_STEPS = 25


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
    return _word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    """Accept 0-8: 8 is the factory reset, the public rate choice stops at 115200."""
    return _word(value, minimum=0, maximum=8)


def _parity_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return _word(value, minimum=0, maximum=0)


def _correction(value: Any) -> int:
    return _word(value, minimum=0, maximum=WORD_MAX)


def _output_mask(value: Any) -> int:
    """Accept any 16-bit word; the device rejects bits above the relay count."""
    return _word(value, minimum=0, maximum=WORD_MAX)


class R4D7G04State(Component):
    """Relay and discrete-input masks: two single-register reads."""

    register_ranges = (
        (HOLDING_OUTPUTS, HOLDING_OUTPUTS),
        (HOLDING_INPUTS, HOLDING_INPUTS),
    )

    outputs = raw_register(HOLDING_OUTPUTS)
    inputs = raw_register(HOLDING_INPUTS)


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

    register_ranges = ((HOLDING_SETTINGS_START, HOLDING_SETTINGS_END),)

    auto_report_ai = raw_register(HOLDING_AUTO_REPORT_AI, writable=_auto_report)
    reserved_f7 = raw_register(HOLDING_RESERVED_F7)
    auto_report_di = raw_register(HOLDING_AUTO_REPORT_DI, writable=_auto_report)
    reserved_f9 = raw_register(HOLDING_RESERVED_F9)
    relation = raw_register(HOLDING_RELATION, writable=_relation)
    factory_reset = raw_register(HOLDING_FACTORY_RESET, writable=_reset)
    return_time = raw_register(HOLDING_RETURN_TIME, writable=_return_time)
    address = raw_register(HOLDING_ADDRESS, writable=_address)
    baudrate_code = raw_register(HOLDING_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(HOLDING_PARITY, writable=_parity_code)


class R4D7G04OutputMask(Component):
    """The output mask written as a whole word instead of one coil."""

    register_ranges = ((HOLDING_OUTPUTS, HOLDING_OUTPUTS),)

    mask = raw_register(HOLDING_OUTPUTS, writable=_output_mask)


__all__ = [
    "R4D7G04AnalogInputs",
    "R4D7G04Corrections",
    "R4D7G04OutputMask",
    "R4D7G04Settings",
    "R4D7G04State",
]
