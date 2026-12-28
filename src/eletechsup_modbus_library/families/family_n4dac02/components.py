"""Declarative register map of the N4DAC02 family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register, repeating_group

from eletechsup_modbus_library.const import MAX_WORD
from eletechsup_modbus_library.values import register_word

from .const import (
    COEFFICIENT_END,
    COEFFICIENT_START,
    MAX_ADDRESS,
    OUTPUT_END,
    OUTPUT_START,
    RESET_CODE,
    SETTINGS_END,
    SETTINGS_START,
)


def _word(value: Any) -> int:
    """Accept one raw 16-bit word."""
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _address(value: Any) -> int:
    """Accept the tested address range 1..254."""
    return register_word(value, minimum=1, maximum=MAX_ADDRESS)


def _baudrate_code(value: Any) -> int:
    """Accept speed codes 0..4 and the reset code 5."""
    return register_word(value, minimum=0, maximum=RESET_CODE)


class N4DAC02OutputWord(Component):
    """One voltage setpoint word at the instance's register."""

    value = raw_register(OUTPUT_START, writable=_word)


class N4DAC02CoefficientWord(Component):
    """One output coefficient word at the instance's register."""

    value = raw_register(COEFFICIENT_START, writable=_word)


class _N4DAC02Words(Component):
    """Base for arrays of indexed raw output words."""

    channels: list[N4DAC02OutputWord] | list[N4DAC02CoefficientWord]

    def channel_value(self, channel: int) -> int | None:
        """Return the raw word of one channel."""
        return self.channels[channel].value

    async def write_channel(self, channel: int, value: int) -> None:
        """Write one word through its array instance."""
        await self.channels[channel].write("value", value)


class N4DAC02Outputs(_N4DAC02Words):
    """The two voltage setpoints at 0x0000-0x0001."""

    register_ranges = ((OUTPUT_START, OUTPUT_END),)

    channels = repeating_group(2, N4DAC02OutputWord, stride=1)


class N4DAC02Coefficients(_N4DAC02Words):
    """The two output coefficients at 0x0007-0x0008."""

    register_ranges = ((COEFFICIENT_START, COEFFICIENT_END),)

    channels = repeating_group(2, N4DAC02CoefficientWord, stride=1)


class N4DAC02Settings(Component):
    """Address and speed/reset in the two-register window 0x000E-0x000F."""

    register_ranges = ((SETTINGS_START, SETTINGS_END),)

    address = raw_register(SETTINGS_START, writable=_address)
    baudrate_code = raw_register(SETTINGS_END, writable=_baudrate_code)


__all__ = [
    "N4DAC02Coefficients",
    "N4DAC02Outputs",
    "N4DAC02Settings",
]
