"""Declarative register map of the PTDNC04 family."""

from __future__ import annotations

from typing import Any

from modbus_connection.model import Component, raw_register, repeating_group

from eletechsup_modbus_library.const import (
    MAX_AUTO_REPORT_SECONDS,
    MAX_WORD,
    SETTINGS_ADDRESS,
    SETTINGS_BAUDRATE,
    SETTINGS_FACTORY_RESET,
    SETTINGS_PARITY,
    SETTINGS_RETURN_TIME,
)
from eletechsup_modbus_library.values import register_word

HOLDING_TEMPERATURE_START = 0x0000
HOLDING_RESISTANCE_START = 0x0020
HOLDING_TEMPERATURE_CORRECTION_START = 0x0040
HOLDING_RESISTANCE_CORRECTION_START = 0x0060
HOLDING_TIMEOUT = 0x00F3
HOLDING_RESERVED_F4 = 0x00F4
HOLDING_RESOLUTION = 0x00F5
HOLDING_RESERVED_F6 = 0x00F6
AUTO_REPORT_REGISTER = 0x00FA
WINDOW_START = HOLDING_TIMEOUT
WINDOW_END = SETTINGS_PARITY
CHANNELS = 4


def _timeout(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


def _resolution(value: Any) -> int:
    return register_word(value, minimum=0, maximum=1)


def _auto_report(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_AUTO_REPORT_SECONDS)


def _reset(value: Any) -> int:
    return register_word(value, minimum=0, maximum=0)


def _return_time(value: Any) -> int:
    return register_word(value, minimum=0, maximum=1000)


def _address(value: Any) -> int:
    return register_word(value, minimum=1, maximum=247)


def _baudrate_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=8)


def _parity_code(value: Any) -> int:
    return register_word(value, minimum=0, maximum=2)


def _correction(value: Any) -> int:
    return register_word(value, minimum=0, maximum=MAX_WORD)


class PTDNC04TemperatureChannel(Component):
    """One temperature word at the instance's register."""

    value = raw_register(HOLDING_TEMPERATURE_START)


class PTDNC04ResistanceChannel(Component):
    """One resistance word at the instance's register."""

    value = raw_register(HOLDING_RESISTANCE_START)


class PTDNC04TemperatureCorrection(Component):
    """One write-only temperature correction."""

    value = raw_register(HOLDING_TEMPERATURE_CORRECTION_START, writable=_correction)


class PTDNC04ResistanceCorrection(Component):
    """One write-only resistance correction."""

    value = raw_register(HOLDING_RESISTANCE_CORRECTION_START, writable=_correction)


class PTDNC04Measurements(Component):
    """Four temperatures and four resistances as two arrays."""

    register_ranges = (
        (HOLDING_TEMPERATURE_START, HOLDING_TEMPERATURE_START + CHANNELS - 1),
        (HOLDING_RESISTANCE_START, HOLDING_RESISTANCE_START + CHANNELS - 1),
    )

    temperatures = repeating_group(CHANNELS, PTDNC04TemperatureChannel, stride=1)
    resistances = repeating_group(CHANNELS, PTDNC04ResistanceChannel, stride=1)

    def channel_value(self, channel: int) -> int | None:
        """Return temperature for even channels and resistance for odd channels."""
        index, quantity = divmod(channel, 2)
        if quantity == 0:
            return self.temperatures[index].value
        return self.resistances[index].value


class PTDNC04Corrections(Component):
    """Absolute, write-only corrections for four temperatures and resistances."""

    register_ranges = (
        (HOLDING_TEMPERATURE_CORRECTION_START, HOLDING_TEMPERATURE_CORRECTION_START + CHANNELS - 1),
        (HOLDING_RESISTANCE_CORRECTION_START, HOLDING_RESISTANCE_CORRECTION_START + CHANNELS - 1),
    )

    temperatures = repeating_group(CHANNELS, PTDNC04TemperatureCorrection, stride=1)
    resistances = repeating_group(CHANNELS, PTDNC04ResistanceCorrection, stride=1)

    def correction_value(self, channel: int) -> int | None:
        """Return the coefficient for the channel's quantity."""
        index, quantity = divmod(channel, 2)
        if quantity == 0:
            return self.temperatures[index].value
        return self.resistances[index].value

    async def write_channel(self, channel: int, value: int) -> None:
        """Write the coefficient for the channel's quantity."""
        index, quantity = divmod(channel, 2)
        target = self.temperatures[index] if quantity == 0 else self.resistances[index]
        await target.write("value", value)


class PTDNC04ReservedWord(Component):
    """One of the four reserved words 0x00F6-0x00F9."""

    value = raw_register(HOLDING_RESERVED_F6)


class PTDNC04Settings(Component):
    """The settings block 0x00F3-0x00FF, read as one request."""

    register_ranges = ((WINDOW_START, WINDOW_END),)

    timeout = raw_register(HOLDING_TIMEOUT, writable=_timeout)
    reserved_f4 = raw_register(HOLDING_RESERVED_F4)
    resolution = raw_register(HOLDING_RESOLUTION, writable=_resolution)
    reserved = repeating_group(4, PTDNC04ReservedWord, stride=1)
    auto_report = raw_register(AUTO_REPORT_REGISTER, writable=_auto_report)
    factory_reset = raw_register(SETTINGS_FACTORY_RESET, writable=_reset)
    return_time = raw_register(SETTINGS_RETURN_TIME, writable=_return_time)
    address = raw_register(SETTINGS_ADDRESS, writable=_address)
    baudrate_code = raw_register(SETTINGS_BAUDRATE, writable=_baudrate_code)
    parity_code = raw_register(SETTINGS_PARITY, writable=_parity_code)


__all__ = [
    "PTDNC04Corrections",
    "PTDNC04Measurements",
    "PTDNC04ReservedWord",
    "PTDNC04ResistanceChannel",
    "PTDNC04ResistanceCorrection",
    "PTDNC04Settings",
    "PTDNC04TemperatureChannel",
    "PTDNC04TemperatureCorrection",
]
