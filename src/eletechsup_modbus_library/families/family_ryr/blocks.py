"""Digital block of the RYR family: a relay mask plus per-channel commands."""

from __future__ import annotations

from typing import override

from eletechsup_modbus_library.blocks import DigitalBlock
from eletechsup_modbus_library.commands import COMMAND_REGISTER_CODES, DOControlCommand
from eletechsup_modbus_library.const import OUTPUT_REGISTER_START
from eletechsup_modbus_library.errors import (
    ChannelOutOfRangeError,
    UnsupportedOperationError,
    ValueOutOfRangeError,
)

from .const import RYR_MAX_DELAY_SECONDS

__all__ = ["RyrDigitalBlock"]


class RyrDigitalBlock(DigitalBlock):
    """The relay mask of RYR, plus the command register that switches one relay."""

    @override
    async def send_command(
        self,
        channel: int,
        command: DOControlCommand,
        *,
        delay_seconds: int | None = None,
    ) -> None:
        """Write one command to the chosen channel's command register.

        The generic command is mapped to the RYR code here. A delayed command
        packs its delay into the low byte and requires ``delay_seconds``; every
        other command refuses it. ``ALL_ON`` and ``ALL_OFF`` are documented for
        channel 1 (one-based; register 0 here) but the firmware accepts them
        from any channel, so they are written to the channel the caller chose.
        The write is not read back: momentary, interlock, delay and the global
        commands change the relay later or at once.
        """
        if not 0 <= channel < self._profile.digital_outputs:
            raise ChannelOutOfRangeError(channel, self._profile.digital_outputs)
        command = self._require_command(command)
        code = COMMAND_REGISTER_CODES.get(command)
        if code is None:
            raise UnsupportedOperationError(self._profile.model, f"command {command.value!r}")
        if command is DOControlCommand.DELAY:
            if delay_seconds is None:
                message = "DELAY requires delay_seconds"
                raise ValueError(message)
            value = code | self._delay(delay_seconds)
        else:
            if delay_seconds is not None:
                message = "delay_seconds is only valid with DELAY"
                raise ValueError(message)
            value = code
        await self._unit.write_register(OUTPUT_REGISTER_START + channel, value)

    @staticmethod
    def _require_command(command: object) -> DOControlCommand:
        """Return a generic command, rejecting a raw code or unknown value."""
        if not isinstance(command, DOControlCommand):
            message = f"expected a DOControlCommand, got {command!r}"
            raise ValueError(message)
        return command

    @staticmethod
    def _delay(seconds: int) -> int:
        """Validate the low byte of a delayed command."""
        if isinstance(seconds, bool) or not isinstance(seconds, int):
            message = f"expected delay seconds, got {seconds!r}"
            raise ValueError(message)
        if not 0 <= seconds <= RYR_MAX_DELAY_SECONDS:
            raise ValueOutOfRangeError("delay seconds", seconds, 0, RYR_MAX_DELAY_SECONDS)
        return seconds
