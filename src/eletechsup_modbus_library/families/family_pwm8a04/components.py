"""Declarative register map of the PWM8A04 family: frequencies, duties and settings."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register, repeating_group

from eletechsup_modbus_library.const import (
    MAX_BAUDRATE_CODE,
    MAX_PARITY_CODE,
    MAX_WORD,
    SETTINGS_ADDRESS,
    SETTINGS_BAUDRATE,
    SETTINGS_FACTORY_RESET,
    SETTINGS_PARITY,
    SETTINGS_RETURN_TIME,
)
from eletechsup_modbus_library.values import register_word

FREQUENCY_START = 0x0000
FREQUENCY_END = 0x0002
DUTY_START = 0x0070
DUTY_END = 0x0072
WINDOW_START = SETTINGS_FACTORY_RESET
WINDOW_END = SETTINGS_PARITY

#: The documented maximum. The device refuses 20001 and above with code 03; 0 is
#: accepted and holds the channel low, which is how a channel is switched off.
MAX_FREQUENCY = 20_000
MAX_DUTY = 100

#: The tested range is 1..247; 248 and above answer with code 03.
MAX_ADDRESS = 247


def _frequency(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_FREQUENCY)


def _duty(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_DUTY)


def _reset(value: Any) -> int:
    """Only zero resets: the device answers any other value with code 03."""
    return register_word(value, minimum=0, maximum=0)


def _return_time(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _address(value: Any) -> int:
    return register_word(value, minimum=1, maximum=MAX_ADDRESS)


def _baudrate_code(value: Any) -> int:
    """Accept speed codes 0..7; code 8 is the factory reset and is not a speed."""
    return register_word(value, minimum=0, maximum=MAX_BAUDRATE_CODE)


def _parity(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_PARITY_CODE)


class PWM8A04Frequency(Component):
    """One channel frequency at the instance's register."""

    value = raw_register(0, writable=_frequency)


class PWM8A04Duty(Component):
    """One channel duty cycle at the instance's register."""

    value = raw_register(DUTY_START, writable=_duty)


class _FrequencyChannels(Component):
    """Base for the three-channel frequency array."""

    channels: list[PWM8A04Frequency]

    def channel_value(self, channel: int) -> int | None:
        """Return the raw frequency word of one channel."""
        return self.channels[channel].value

    async def write_channel(self, channel: int, value: int) -> None:
        """Write one frequency through its array instance."""
        await self.channels[channel].write("value", value)


class _DutyChannels(Component):
    """Base for the three-channel duty-cycle array."""

    channels: list[PWM8A04Duty]

    def channel_value(self, channel: int) -> int | None:
        """Return the raw duty-cycle word of one channel."""
        return self.channels[channel].value

    async def write_channel(self, channel: int, value: int) -> None:
        """Write one duty cycle through its array instance."""
        await self.channels[channel].write("value", value)


class PWM8A04Frequencies(_FrequencyChannels):
    """Three frequencies in one holding block."""

    register_ranges = ((FREQUENCY_START, FREQUENCY_END),)

    channels = repeating_group(3, PWM8A04Frequency, stride=1)


class PWM8A04Duties(_DutyChannels):
    """Three duty cycles in one holding block."""

    register_ranges = ((DUTY_START, DUTY_END),)

    channels = repeating_group(3, PWM8A04Duty, stride=1)


class PWM8A04Settings(Component):
    """Reset, delay, address, speed and parity in one five-register window."""

    register_ranges = ((WINDOW_START, WINDOW_END),)

    factory_reset = raw_register(SETTINGS_FACTORY_RESET, writable=_reset)
    return_time = raw_register(SETTINGS_RETURN_TIME, writable=_return_time)
    address = raw_register(SETTINGS_ADDRESS, writable=_address)
    baudrate_code = raw_register(SETTINGS_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(SETTINGS_PARITY, writable=_parity)


__all__ = [
    "DUTY_END",
    "DUTY_START",
    "FREQUENCY_END",
    "FREQUENCY_START",
    "MAX_ADDRESS",
    "MAX_BAUDRATE_CODE",
    "MAX_DUTY",
    "MAX_FREQUENCY",
    "MAX_PARITY_CODE",
    "SETTINGS_ADDRESS",
    "SETTINGS_BAUDRATE",
    "SETTINGS_FACTORY_RESET",
    "SETTINGS_PARITY",
    "SETTINGS_RETURN_TIME",
    "WINDOW_END",
    "WINDOW_START",
    "PWM8A04Duties",
    "PWM8A04Duty",
    "PWM8A04Frequencies",
    "PWM8A04Frequency",
    "PWM8A04Settings",
]
