"""Declarative register map of the PWM8A04 family: frequencies, duties and settings."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register, repeating_group

FREQUENCY_START = 0x0000
FREQUENCY_END = 0x0002
DUTY_START = 0x0070
DUTY_END = 0x0072
HOLDING_FACTORY_RESET = 0x00FB
HOLDING_RETURN_TIME = 0x00FC
HOLDING_ADDRESS = 0x00FD
HOLDING_BAUDRATE = 0x00FE
HOLDING_PARITY = 0x00FF
SETTINGS_START = HOLDING_FACTORY_RESET
SETTINGS_END = HOLDING_PARITY

#: The documented maximum. The device refuses 20001 and above with code 03; 0 is
#: accepted and holds the channel low, which is how a channel is switched off.
MAX_FREQUENCY = 20_000
MAX_DUTY = 100

#: The answer delay counts 1 ms steps, 0..1000. Above 1000 the device clears the
#: register instead of answering with an error, so the value is refused here.
MAX_RETURN_TIME_STEPS = 1000

#: The tested range is 1..247; 248 and above answer with code 03.
MAX_ADDRESS = 247

#: Codes 0..7 are speeds; code 8 is a factory reset, not a speed.
MAX_BAUDRATE_CODE = 7
MAX_PARITY_CODE = 2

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


def _frequency(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_FREQUENCY)


def _duty(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_DUTY)


def _reset(value: Any) -> int:
    """Only zero resets: the device answers any other value with code 03."""
    return _word(value, minimum=0, maximum=0)


def _return_time(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_RETURN_TIME_STEPS)


def _address(value: Any) -> int:
    return _word(value, minimum=1, maximum=MAX_ADDRESS)


def _baudrate_code(value: Any) -> int:
    """Accept speed codes 0..7; code 8 is the factory reset and is not a speed."""
    return _word(value, minimum=0, maximum=MAX_BAUDRATE_CODE)


def _parity(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_PARITY_CODE)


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

    register_ranges = ((SETTINGS_START, SETTINGS_END),)

    factory_reset = raw_register(HOLDING_FACTORY_RESET, writable=_reset)
    return_time = raw_register(HOLDING_RETURN_TIME, writable=_return_time)
    address = raw_register(HOLDING_ADDRESS, writable=_address)
    baudrate_code = raw_register(HOLDING_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(HOLDING_PARITY, writable=_parity)


__all__ = [
    "DUTY_END",
    "DUTY_START",
    "FREQUENCY_END",
    "FREQUENCY_START",
    "HOLDING_ADDRESS",
    "HOLDING_BAUDRATE",
    "HOLDING_FACTORY_RESET",
    "HOLDING_PARITY",
    "HOLDING_RETURN_TIME",
    "MAX_ADDRESS",
    "MAX_BAUDRATE_CODE",
    "MAX_DUTY",
    "MAX_FREQUENCY",
    "MAX_PARITY_CODE",
    "MAX_RETURN_TIME_STEPS",
    "SETTINGS_END",
    "SETTINGS_START",
    "PWM8A04Duties",
    "PWM8A04Duty",
    "PWM8A04Frequencies",
    "PWM8A04Frequency",
    "PWM8A04Settings",
]
