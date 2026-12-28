"""Channels: one addressable value inside a block.

A channel is what a caller and the integration iterate over: it names its
terminal, reads its value and, if it is writable, writes it. The block behind it
owns the frame, the register map and the verification.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .blocks import AnalogInputBlock, AnalogOutputBlock, DigitalBlock, PwmOutputBlock
    from .profiles import AnalogInputSpec, AnalogOutputSpec, PwmOutputSpec

__all__ = [
    "AnalogInput",
    "AnalogOutputChannel",
    "Channel",
    "DigitalInput",
    "DigitalOutput",
    "PwmOutput",
]


class Channel:
    """Common identity of a channel: index, key and terminal."""

    def __init__(self, index: int, key: str, terminal: str | None = None) -> None:
        """Keep the position and the marking of the channel."""
        self.index = index
        self.key = key
        self.terminal = terminal

    def __repr__(self) -> str:
        """Name the channel by its key."""
        return f"{type(self).__name__}(key={self.key!r})"


class DigitalOutput(Channel):
    """One output bit: a coil on a device whose channels are also a mask."""

    def __init__(self, block: DigitalBlock, index: int, key: str) -> None:
        """Bind the channel to its block and channel number."""
        super().__init__(index, key)
        self._block = block

    @property
    def value(self) -> bool | None:
        """Return the last known state of this output."""
        return self._block.output_bit(self.index)

    async def set(self, on: bool) -> None:  # noqa: FBT001
        """Switch this output with one coil write."""
        await self._block.write_output(self.index, on=on)


class DigitalInput(Channel):
    """One input bit of the digital block."""

    def __init__(self, block: DigitalBlock, index: int, key: str) -> None:
        """Bind the channel to its block and channel number."""
        super().__init__(index, key)
        self._block = block

    @property
    def value(self) -> bool | None:
        """Return the last known state of this input."""
        return self._block.input_bit(self.index)


class AnalogInput(Channel):
    """One measured channel: a value in its unit and a correction word."""

    def __init__(self, block: AnalogInputBlock, index: int, spec: AnalogInputSpec) -> None:
        """Bind the channel to its block and to the profile specification."""
        super().__init__(index, spec.key, spec.terminal)
        self._block = block
        self.spec = spec

    @property
    def value(self) -> float | None:
        """Return the last known value in the unit of the channel."""
        return self._block.channel_value(self.index)

    @property
    def correction(self) -> int | None:
        """Return the last known correction word of the channel."""
        return self._block.correction_value(self.index)

    async def set_correction(self, value: int) -> None:
        """Write the correction of this channel."""
        await self._block.write_correction(self.index, value)


class AnalogOutputChannel(Channel):
    """One voltage output: its stored setpoint and output coefficient."""

    def __init__(self, block: AnalogOutputBlock, index: int, spec: AnalogOutputSpec) -> None:
        """Bind the channel to its block and to the profile specification."""
        super().__init__(index, spec.key, spec.terminal)
        self._block = block
        self.spec = spec

    @property
    def value(self) -> float | None:
        """Return the stored setpoint in volts, not a measured output."""
        return self._block.voltage_value(self.index)

    @property
    def coefficient(self) -> int | None:
        """Return the last read output coefficient word, if any."""
        return self._block.coefficient_value(self.index)

    async def set_voltage(self, volts: float) -> None:
        """Write one setpoint in volts and confirm the stored word."""
        await self._block.write_voltage(self.index, volts)

    async def set_coefficient(self, value: int) -> None:
        """Write the output coefficient and confirm the stored word."""
        await self._block.write_coefficient(self.index, value)


class PwmOutput(Channel):
    """One PWM output: a frequency and a duty cycle."""

    def __init__(self, block: PwmOutputBlock, index: int, spec: PwmOutputSpec) -> None:
        """Bind the channel to its block and to the profile specification."""
        super().__init__(index, spec.key, spec.terminal)
        self._block = block
        self.spec = spec

    @property
    def frequency(self) -> int | None:
        """Return the last known frequency in hertz."""
        return self._block.frequency_value(self.index)

    @property
    def duty(self) -> int | None:
        """Return the last known duty cycle in whole percent."""
        return self._block.duty_value(self.index)

    async def set_frequency(self, hertz: int) -> None:
        """Write the frequency of this channel."""
        await self._block.write_frequency(self.index, hertz)

    async def set_duty(self, percent: int) -> None:
        """Write the duty cycle of this channel."""
        await self._block.write_duty(self.index, percent)
