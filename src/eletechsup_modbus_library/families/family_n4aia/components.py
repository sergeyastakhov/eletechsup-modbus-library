"""Declarative register map of the N4AIA family: input channels and settings."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register, repeating_group

from eletechsup_modbus_library.const import MAX_AUTO_REPORT_SECONDS, MAX_MODBUS_ADDRESS

WORD_MAX = 0xFFFF

INPUT_START = 0x0000
INPUT_END_08 = 0x0007
INPUT_END_16 = 0x000F
INPUT_END_24 = 0x0017
CORRECTION_START = 0x00C0
CORRECTION_END_08 = 0x00C7
CORRECTION_END_16 = 0x00CF
CORRECTION_END_24 = 0x00D7
HOLDING_AUTO_REPORT = 0x00F6
HOLDING_PRODUCT_ID = 0x00F7
HOLDING_FACTORY_RESET = 0x00FB
HOLDING_RETURN_TIME = 0x00FC
HOLDING_ADDRESS = 0x00FD
HOLDING_BAUDRATE = 0x00FE
HOLDING_PARITY = 0x00FF

#: The family keeps the answer delay in 40 ms steps and the register keeps 0..25.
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


def _return_time(value: Any) -> int:
    return _word(value, minimum=0, maximum=MAX_RETURN_TIME_STEPS)


def _address(value: Any) -> int:
    return _word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=7)


def _parity_code(value: Any) -> int:
    return _word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return _word(value, minimum=0, maximum=0)


def _correction(value: Any) -> int:
    return _word(value, minimum=0, maximum=WORD_MAX)


class N4AIAChannel(Component):
    """One analog channel: a single word at the instance's register."""

    register_space = "input"
    value = raw_register(0)


class N4AIACorrection(Component):
    """One correction coefficient at the instance's register."""

    value = raw_register(CORRECTION_START, writable=_correction)


class _AnalogChannels(Component):
    """Base for a repeating channel array, with index-based access."""

    channels: list[N4AIAChannel]

    def channel_value(self, channel: int) -> int | None:
        """Return the raw word of one channel."""
        return self.channels[channel].value


class _CorrectionChannels(Component):
    """Base for a repeating correction array, with index-based access and writes."""

    channels: list[N4AIACorrection]

    def correction_value(self, channel: int) -> int | None:
        """Return the coefficient of one channel."""
        return self.channels[channel].value

    async def write_channel(self, channel: int, value: int) -> None:
        """Write one coefficient through its array instance."""
        await self.channels[channel].write("value", value)


class N4AIAAnalog08(_AnalogChannels):
    """Eight current channels in one input block."""

    register_space = "input"
    register_ranges = ((INPUT_START, INPUT_END_08),)

    channels = repeating_group(8, N4AIAChannel, stride=1)


class N4AIAAnalog16(_AnalogChannels):
    """Fifteen current channels followed by one voltage channel."""

    register_space = "input"
    register_ranges = ((INPUT_START, INPUT_END_16),)

    channels = repeating_group(16, N4AIAChannel, stride=1)


class N4AIAAnalog24(_AnalogChannels):
    """Twenty-two current channels followed by two voltage channels."""

    register_space = "input"
    register_ranges = ((INPUT_START, INPUT_END_24),)

    channels = repeating_group(24, N4AIAChannel, stride=1)


class N4AIACorrections08(_CorrectionChannels):
    """Eight correction coefficients in one holding block."""

    register_ranges = ((CORRECTION_START, CORRECTION_END_08),)

    channels = repeating_group(8, N4AIACorrection, stride=1)


class N4AIACorrections16(_CorrectionChannels):
    """Sixteen correction coefficients in one holding block."""

    register_ranges = ((CORRECTION_START, CORRECTION_END_16),)

    channels = repeating_group(16, N4AIACorrection, stride=1)


class N4AIACorrections24(_CorrectionChannels):
    """Twenty-four correction coefficients in one holding block."""

    register_ranges = ((CORRECTION_START, CORRECTION_END_24),)

    channels = repeating_group(24, N4AIACorrection, stride=1)


class N4AIASettings(Component):
    """The settings block, read as two documented windows."""

    register_ranges = (
        (HOLDING_AUTO_REPORT, HOLDING_PRODUCT_ID),
        (HOLDING_FACTORY_RESET, HOLDING_PARITY),
    )

    auto_report = raw_register(HOLDING_AUTO_REPORT, writable=_auto_report)
    product_id = raw_register(HOLDING_PRODUCT_ID)
    factory_reset = raw_register(HOLDING_FACTORY_RESET, writable=_reset)
    return_time = raw_register(HOLDING_RETURN_TIME, writable=_return_time)
    address = raw_register(HOLDING_ADDRESS, writable=_address)
    baudrate_code = raw_register(HOLDING_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(HOLDING_PARITY, writable=_parity_code)


__all__ = [
    "CORRECTION_END_08",
    "CORRECTION_END_16",
    "CORRECTION_END_24",
    "CORRECTION_START",
    "INPUT_END_08",
    "INPUT_END_16",
    "INPUT_END_24",
    "INPUT_START",
    "N4AIAAnalog08",
    "N4AIAAnalog16",
    "N4AIAAnalog24",
    "N4AIAChannel",
    "N4AIACorrection",
    "N4AIACorrections08",
    "N4AIACorrections16",
    "N4AIACorrections24",
    "N4AIASettings",
]
