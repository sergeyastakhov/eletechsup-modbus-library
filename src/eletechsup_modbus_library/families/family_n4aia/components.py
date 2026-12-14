"""Declarative register map of the N4AIA family: input channels and settings."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register, repeating_group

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

INPUT_START = 0x0000
INPUT_END_08 = 0x0007
INPUT_END_16 = 0x000F
INPUT_END_24 = 0x0017
CORRECTION_START = 0x00C0
CORRECTION_END_08 = 0x00C7
CORRECTION_END_16 = 0x00CF
CORRECTION_END_24 = 0x00D7
AUTO_REPORT_REGISTER = 0x00F6


def _auto_report(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _return_time(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _address(value: Any) -> int:
    return register_word(value, minimum=1, maximum=MAX_MODBUS_ADDRESS)


def _baudrate_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=7)


def _parity_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=2)


def _reset(value: Any) -> int:
    return register_word(value, minimum=0, maximum=0)


def _correction(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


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
        (AUTO_REPORT_REGISTER, SETTINGS_PRODUCT_ID),
        (SETTINGS_FACTORY_RESET, SETTINGS_PARITY),
    )

    auto_report = raw_register(AUTO_REPORT_REGISTER, writable=_auto_report)
    product_id = raw_register(SETTINGS_PRODUCT_ID)
    factory_reset = raw_register(SETTINGS_FACTORY_RESET, writable=_reset)
    return_time = raw_register(SETTINGS_RETURN_TIME, writable=_return_time)
    address = raw_register(SETTINGS_ADDRESS, writable=_address)
    baudrate_code = raw_register(SETTINGS_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(SETTINGS_PARITY, writable=_parity_code)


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
