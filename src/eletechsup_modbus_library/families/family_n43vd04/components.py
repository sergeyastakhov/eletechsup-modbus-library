"""Declarative register map of the N43VD04 family: voltages, coefficients and settings."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register, repeating_group

from eletechsup_modbus_library.const import (
    MAX_MODBUS_ADDRESS,
    MAX_WORD,
    SETTINGS_ADDRESS,
    SETTINGS_BAUDRATE,
    SETTINGS_FACTORY_RESET,
    SETTINGS_RETURN_TIME,
)
from eletechsup_modbus_library.values import register_word

MEASUREMENT_START = 0x0000
MEASUREMENT_END = 0x0003
CORRECTION_START = 0x0070
CORRECTION_END = 0x0073
WINDOW_START = SETTINGS_FACTORY_RESET
WINDOW_END = SETTINGS_BAUDRATE


def _return_time(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _address(value: Any) -> int:
    return register_word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    """Accept speed codes 0..4 and the reset code 5; reject the rest."""
    return register_word(value, minimum=0, maximum=5)


def _reset(value: Any) -> int:
    return register_word(value, minimum=0, maximum=0)


def _correction(value: Any) -> int:
    """Accept any 16-bit coefficient: protecting the channel is the caller's decision."""
    return register_word(value, minimum=0, maximum=MAX_WORD)


class N43VD04Channel(Component):
    """One voltage channel at the instance's register."""

    value = raw_register(0)


class N43VD04Correction(Component):
    """One coefficient at the instance's register."""

    value = raw_register(CORRECTION_START, writable=_correction)


class _AnalogChannels(Component):
    """Base for the four-channel voltage array."""

    channels: list[N43VD04Channel]

    def channel_value(self, channel: int) -> int | None:
        """Return the raw word of one voltage channel."""
        return self.channels[channel].value


class _CorrectionChannels(Component):
    """Base for the four-channel coefficient array."""

    channels: list[N43VD04Correction]

    def correction_value(self, channel: int) -> int | None:
        """Return the coefficient of one channel."""
        return self.channels[channel].value

    async def write_channel(self, channel: int, value: int) -> None:
        """Write one coefficient through its array instance."""
        await self.channels[channel].write("value", value)


class N43VD04Measurements(_AnalogChannels):
    """Four voltages in one holding block."""

    register_ranges = ((MEASUREMENT_START, MEASUREMENT_END),)

    channels = repeating_group(4, N43VD04Channel, stride=1)


class N43VD04Corrections(_CorrectionChannels):
    """Four coefficient registers in one holding block."""

    register_ranges = ((CORRECTION_START, CORRECTION_END),)

    channels = repeating_group(4, N43VD04Correction, stride=1)


class N43VD04Settings(Component):
    """Reset, delay, address and speed in one four-register window."""

    register_ranges = ((WINDOW_START, WINDOW_END),)

    factory_reset = raw_register(SETTINGS_FACTORY_RESET, writable=_reset)
    return_time = raw_register(SETTINGS_RETURN_TIME, writable=_return_time)
    address = raw_register(SETTINGS_ADDRESS, writable=_address)
    baudrate_code = raw_register(SETTINGS_BAUDRATE, writable=_baudrate_code)


__all__ = [
    "CORRECTION_END",
    "CORRECTION_START",
    "MEASUREMENT_END",
    "MEASUREMENT_START",
    "SETTINGS_ADDRESS",
    "SETTINGS_BAUDRATE",
    "SETTINGS_FACTORY_RESET",
    "SETTINGS_RETURN_TIME",
    "WINDOW_END",
    "WINDOW_START",
    "N43VD04Channel",
    "N43VD04Correction",
    "N43VD04Corrections",
    "N43VD04Measurements",
    "N43VD04Settings",
]
