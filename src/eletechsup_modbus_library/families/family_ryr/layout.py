"""Register layout of the RYR family: relay masks, commands and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.commands import ControlCommand
from eletechsup_modbus_library.const import COIL_OUTPUT_START, HOLDING_OUTPUTS
from eletechsup_modbus_library.errors import (
    ChannelOutOfRangeError,
    UnsupportedOperationError,
    ValueOutOfRangeError,
)
from eletechsup_modbus_library.layouts import Layout

from .commands import CHANNEL_CODES, GLOBAL_CODES
from .components import RYRSettings, RYRState16, RYRState32
from .constants import RYR_MAX_DELAY_SECONDS, RYR_MAX_SINGLE_MASK_OUTPUTS

if TYPE_CHECKING:
    from modbus_connection.model import Component

__all__ = ["RYRLayout"]


class RYRLayout(Layout):
    """Relay state is a mask; one channel is controlled by its command register."""

    def state_component(self) -> Component | None:
        """One mask register, or two for a model with more than sixteen channels."""
        if self._profile.digital_outputs > RYR_MAX_SINGLE_MASK_OUTPUTS:
            return RYRState32(self._unit)
        return RYRState16(self._unit)

    def settings_component(self) -> Component | None:
        """The five-register settings block, unless the family says there is none."""
        if not self._profile.family.has_service_block:
            return None
        return RYRSettings(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:
        """Write one coil; the coil address equals the channel number."""
        await self._unit.write_coil(COIL_OUTPUT_START + channel, on)

    async def write_digital_outputs_mask(self, mask: int) -> None:
        """Write one register, or both mask registers in one FC16 request."""
        if self._profile.digital_outputs > RYR_MAX_SINGLE_MASK_OUTPUTS:
            await self._unit.write_registers(
                HOLDING_OUTPUTS,
                [mask & 0xFFFF, mask >> 16 & 0xFFFF],
            )
            return
        await self._unit.write_register(HOLDING_OUTPUTS, mask)

    async def send_channel_command(
        self, channel: int, command: ControlCommand, *, delay_seconds: int | None = None
    ) -> None:
        """Write one command to the channel's command register.

        The generic command is mapped to the RYR code here. A delayed command
        packs its delay into the low byte and requires ``delay_seconds``; every
        other command refuses it. The write is not read back: momentary,
        interlock and delay change the relay later.
        """
        if not 0 <= channel < self._profile.digital_outputs:
            raise ChannelOutOfRangeError(channel, self._profile.digital_outputs)
        command = self._require_command(command)
        code = CHANNEL_CODES.get(command)
        if code is None:
            raise UnsupportedOperationError(self._profile.model, f"command {command.value!r}")
        if command is ControlCommand.DELAY:
            if delay_seconds is None:
                message = "DELAY requires delay_seconds"
                raise ValueError(message)
            value = code | self._delay(delay_seconds)
        else:
            if delay_seconds is not None:
                message = "delay_seconds is only valid with DELAY"
                raise ValueError(message)
            value = code
        await self._unit.write_register(COIL_OUTPUT_START + channel, value)

    async def send_global_command(self, command: ControlCommand) -> None:
        """Write all-on or all-off to channel 0, the canonical global register."""
        command = self._require_command(command)
        code = GLOBAL_CODES.get(command)
        if code is None:
            raise UnsupportedOperationError(self._profile.model, f"command {command.value!r}")
        await self._unit.write_register(COIL_OUTPUT_START, code)

    @staticmethod
    def _require_command(command: object) -> ControlCommand:
        """Return a generic command, rejecting a raw code or unknown value."""
        if not isinstance(command, ControlCommand):
            message = f"expected a ControlCommand, got {command!r}"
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
