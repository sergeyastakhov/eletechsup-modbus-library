"""Digital block of the 25IO family: one API over the two command sets.

The set is chosen by the M0 jumper on the board and is not readable as a
register, so the block probes the bus once: a device that answers a coil read
is M0 shorted, a device that refuses it with "illegal function" is the default
set. The probe result is cached and exposed as ``command_set``.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, override

from modbus_connection import IllegalFunctionError
from modbus_connection.model import ComponentGroup

from eletechsup_modbus_library.blocks import (
    AutoReportSettingsBlock,
    DigitalBlock,
    RelationSettingsBlock,
)
from eletechsup_modbus_library.commands import COMMAND_REGISTER_CODES, DOControlCommand
from eletechsup_modbus_library.const import OUTPUT_REGISTER_START
from eletechsup_modbus_library.errors import (
    ChannelOutOfRangeError,
    UnsupportedOperationError,
    ValueNotStoredError,
    ValueOutOfRangeError,
)

from .components import (
    COIL_SET_INPUTS,
    COIL_SET_OUTPUTS,
    COMMAND_REGISTERS,
    COMMAND_SET_INPUT_REGS,
    COMMAND_SET_INPUTS,
    COMMAND_SET_OUTPUTS,
    CoilSetState,
    CommandSetState,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit
    from modbus_connection.model import Raw

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["CommandSet", "DualCommandSetDigitalBlock", "IO25SettingsBlock"]

#: The two ways the 25IO switches an output, chosen by the M0 jumper.
COMMAND_SET_OPEN = 0x0100
COMMAND_SET_CLOSE = 0x0200
MAX_DELAY_SECONDS = 255


class CommandSet(StrEnum):
    """The command set selected by the M0 jumper."""

    DEFAULT = "default"
    M0_SHORTED = "m0_shorted"


class IO25SettingsBlock(RelationSettingsBlock, AutoReportSettingsBlock):
    """The settings of a 25IO: outputs follow inputs, values report periodically."""


class DualCommandSetDigitalBlock(DigitalBlock):
    """The digital block of a 25IO: masks and writes of the detected set."""

    def __init__(self, unit: ModbusUnit, profile: DeviceProfile) -> None:
        """Start on the command set; the first poll probes the real one."""
        super().__init__(unit, profile, CommandSetState(unit))
        self._command_set: CommandSet | None = None

    @property
    def command_set(self) -> str | None:
        """The detected set as a string for diagnostics, or ``None`` before the probe."""
        return None if self._command_set is None else self._command_set.value

    async def async_detect_command_set(self) -> CommandSet:
        """Probe the bus and remember which set the module speaks.

        A coil read answers only when M0 is shorted; the default set refuses it
        with the "illegal function" exception. Any other error means the module
        is not reachable, and the caller has to see it instead of a guessed set.
        """
        try:
            await self._unit.read_coils(OUTPUT_REGISTER_START, 1)
        except IllegalFunctionError:
            command_set = CommandSet.DEFAULT
        else:
            command_set = CommandSet.M0_SHORTED
        self._apply_command_set(command_set)
        return command_set

    def _apply_command_set(self, command_set: CommandSet) -> None:
        """Swap the state component and the poll group to the detected set."""
        if command_set is self._command_set:
            return
        state = (
            CommandSetState(self._unit)
            if command_set is CommandSet.DEFAULT
            else CoilSetState(self._unit)
        )
        self._state = state
        self._components = (state,)
        self._group = ComponentGroup(self._unit, (state,))
        self._command_set = command_set

    async def _require_command_set(self) -> CommandSet:
        """Return the set, probing the bus when it is not known yet."""
        if self._command_set is None:
            return await self.async_detect_command_set()
        return self._command_set

    @override
    async def async_update(self) -> None:
        """Probe the set on the first poll, then read the masks of that set."""
        await self._require_command_set()
        await super().async_update()

    @override
    async def write_output(self, channel: int, *, on: bool) -> None:
        """Switch one output by the rules of the detected set."""
        if not 0 <= channel < self._profile.digital_outputs:
            raise ChannelOutOfRangeError(channel, self._profile.digital_outputs)
        command_set = await self._require_command_set()
        if command_set is CommandSet.M0_SHORTED:
            await super().write_output(channel, on=on)
            return
        await self._unit.write_register(
            OUTPUT_REGISTER_START + channel,
            COMMAND_SET_OPEN if on else COMMAND_SET_CLOSE,
        )
        await self.async_update()
        stored = self.output_bit(channel)
        if stored != on:
            label = f"output {channel + 1}"
            raise ValueNotStoredError(
                label,
                int(on),
                None if stored is None else int(stored),
            )

    @override
    async def set_outputs_mask(self, mask: int) -> None:
        """Write every output at once: command words or coils, then verify the mask."""
        maximum = (1 << self._profile.digital_outputs) - 1
        if isinstance(mask, bool) or not isinstance(mask, int):
            message = f"expected an integer output mask, got {mask!r}"
            raise ValueError(message)
        if not 0 <= mask <= maximum:
            raise ValueOutOfRangeError("outputs mask", mask, 0, maximum)
        command_set = await self._require_command_set()
        if command_set is CommandSet.DEFAULT:
            words = [
                COMMAND_SET_OPEN if mask >> channel & 1 else COMMAND_SET_CLOSE
                for channel in range(self._profile.digital_outputs)
            ]
            await self._unit.write_registers(OUTPUT_REGISTER_START, words)
        else:
            coils = [bool(mask >> channel & 1) for channel in range(self._profile.digital_outputs)]
            await self._unit.write_coils(OUTPUT_REGISTER_START, coils)
        await self.async_update()
        stored = self.outputs_mask
        if stored != mask:
            raise ValueNotStoredError("outputs mask", mask, stored)

    @override
    async def send_command(
        self,
        channel: int,
        command: DOControlCommand,
        *,
        delay_seconds: int | None = None,
    ) -> None:
        """Write one command to the channel, only in the command set.

        The coil set has no command registers, so the call is refused before a
        frame instead of writing a coil with a command code.
        """
        if not 0 <= channel < self._profile.digital_outputs:
            raise ChannelOutOfRangeError(channel, self._profile.digital_outputs)
        command_set = await self._require_command_set()
        if command_set is CommandSet.M0_SHORTED:
            raise UnsupportedOperationError(self._profile.model, "digital output command")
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

    @override
    async def async_read_raw(self) -> Raw:
        """Read the registers of the detected set without touching the cached values."""
        command_set = await self._require_command_set()
        ranges = (
            (
                COMMAND_REGISTERS,
                (COMMAND_SET_OUTPUTS, COMMAND_SET_OUTPUTS + 1),
                COMMAND_SET_INPUT_REGS,
                (COMMAND_SET_INPUTS, COMMAND_SET_INPUTS + 1),
            )
            if command_set is CommandSet.DEFAULT
            else (
                (COIL_SET_OUTPUTS, COIL_SET_OUTPUTS + 1),
                (COIL_SET_INPUTS, COIL_SET_INPUTS + 1),
            )
        )
        values: dict[int, int] = {}
        for start, end in ranges:
            data = await self._unit.read_holding_registers(start, end - start + 1)
            for offset, value in enumerate(data):
                values[start + offset] = value
        return {"holding": values}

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
        if not 0 <= seconds <= MAX_DELAY_SECONDS:
            raise ValueOutOfRangeError("delay seconds", seconds, 0, MAX_DELAY_SECONDS)
        return seconds
