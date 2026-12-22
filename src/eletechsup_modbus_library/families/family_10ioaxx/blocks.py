"""Settings block of the 10IOAXX family: relation, reporting and firmware variant."""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING, override

from modbus_connection import ModbusProtocolError

from eletechsup_modbus_library.blocks import (
    AutoReportSettingsBlock,
    RelationSettingsBlock,
)
from eletechsup_modbus_library.const import SETTINGS_RETURN_TIME
from eletechsup_modbus_library.errors import (
    UnsupportedOperationError,
    ValueNotStoredError,
    ValueOutOfRangeError,
)
from eletechsup_modbus_library.settings import SettingSpec

from .const import (
    FIRMWARE_PROBE_RETURN_TIME,
    MAX_RETURN_TIME_MS,
    MAX_RETURN_TIME_STEPS,
    RETURN_TIME_STEP_MS,
    SLOW_MAX_RETURN_TIME_STEPS,
    SLOW_RETURN_TIME_STEP_MS,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit
    from modbus_connection.model import Component

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["IOAXXSettingsBlock"]


class IOAXXSettingsBlock(RelationSettingsBlock, AutoReportSettingsBlock):
    """The settings of a 10IOAXX: relation, reporting and the firmware variant.

    Two firmwares share the register map. The fast one counts the answer delay
    in 1 ms steps up to 1000; the slow one in 40 ms steps up to 25, and any
    larger value clears the register. The variant is detected from how 0x00FC
    behaves: a value already above 25 is fast, otherwise writing 26 leaves 26
    on the fast firmware and 0 on the slow one. The original value is restored.
    Both stop at 1000 ms, so the delay API is always in milliseconds.
    """

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        component: Component,
    ) -> None:
        """Start on the fast-firmware facts until the first poll detects the variant."""
        super().__init__(unit, profile, component)
        self._firmware: str | None = None
        self._step_ms = RETURN_TIME_STEP_MS
        self._max_steps = MAX_RETURN_TIME_STEPS

    @property
    def firmware(self) -> str | None:
        """The detected variant, ``fast`` or ``slow``, or ``None`` before the poll."""
        return self._firmware

    @property
    def return_time_step_ms(self) -> int:
        """The answer-delay step of the detected firmware, in milliseconds."""
        return self._step_ms

    @property
    def max_return_time_steps(self) -> int:
        """The answer-delay limit of the detected firmware, in its own steps."""
        return self._max_steps

    @property
    def max_return_time_ms(self) -> int:
        """The answer-delay limit in milliseconds: 1000 on both firmwares."""
        return self._max_steps * self._step_ms

    def _return_time_spec(self) -> SettingSpec:
        """Describe the answer delay with the detected firmware's step and limit."""
        return SettingSpec(
            name="return_time",
            address=SETTINGS_RETURN_TIME,
            minimum=0.0,
            maximum=float(self._max_steps * self._step_ms),
            step=float(self._step_ms),
            unit="ms",
            raw_minimum=0,
            raw_maximum=self._max_steps,
            integer=True,
        )

    async def async_detect_firmware(self) -> str:
        """Determine the firmware from how the answer-delay register behaves.

        The slow firmware accepts only 0..25 steps and writing 26 clears the
        register; the fast firmware keeps 26. A value already above 25 can only
        be the fast firmware, so it needs no write. Otherwise the original value
        is read, 26 is written and the result is checked; the original value is
        restored and read back in any case. Response timing is never used.
        """
        words = await self._unit.read_holding_registers(SETTINGS_RETURN_TIME, 1)
        original = words[0]
        slow = False
        if original <= SLOW_MAX_RETURN_TIME_STEPS:
            probe = FIRMWARE_PROBE_RETURN_TIME
            try:
                # The slow firmware answers the write with 0. The transport
                # rejects that echo mismatch, but the register has changed;
                # the readback below decides.
                with contextlib.suppress(ModbusProtocolError):
                    await self._unit.write_register(SETTINGS_RETURN_TIME, probe)
                words = await self._unit.read_holding_registers(SETTINGS_RETURN_TIME, 1)
                stored = words[0]
                if stored == 0:
                    slow = True
                elif stored != probe:
                    raise ValueNotStoredError("return time probe", probe, stored)
            finally:
                await self._unit.write_register(SETTINGS_RETURN_TIME, original)
                words = await self._unit.read_holding_registers(SETTINGS_RETURN_TIME, 1)
                restored = words[0]
                if restored != original:
                    raise ValueNotStoredError("return time", original, restored)
        self._firmware = "slow" if slow else "fast"
        self._step_ms = SLOW_RETURN_TIME_STEP_MS if slow else RETURN_TIME_STEP_MS
        self._max_steps = SLOW_MAX_RETURN_TIME_STEPS if slow else MAX_RETURN_TIME_STEPS
        return self._firmware

    async def _ensure_firmware(self) -> None:
        """Detect the variant when it is not known yet."""
        if self._firmware is None:
            await self.async_detect_firmware()

    @override
    async def async_update(self) -> None:
        """Detect the firmware once, then read the settings block."""
        await self._ensure_firmware()
        await super().async_update()

    @property
    @override
    def return_time_ms(self) -> int | None:
        """The answer delay in milliseconds, converted with the detected step."""
        raw = self._word("return_time")
        return None if raw is None else raw * self._step_ms

    @override
    async def set_return_time(self, milliseconds: int) -> int:
        """Write the answer delay in milliseconds, rounded to the firmware step.

        The slow firmware only takes multiples of 40 ms, so 100 ms becomes two
        steps, 80 ms. A value above 1000 ms is refused before a frame.
        """
        if not self._profile.family.has_return_time:
            raise UnsupportedOperationError(self._profile.model, "return time write")
        if not 0 <= milliseconds <= MAX_RETURN_TIME_MS:
            raise ValueOutOfRangeError("return time", milliseconds, 0, MAX_RETURN_TIME_MS)
        await self._ensure_firmware()
        return await super().set_return_time(milliseconds)
