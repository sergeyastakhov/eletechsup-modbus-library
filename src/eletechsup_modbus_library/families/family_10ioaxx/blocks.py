"""Settings block of the 10IOAXX family: relation, reporting and firmware variant."""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING, Final, override

from eletechsup_modbus_library.blocks import (
    AutoReportSettingsBlock,
    RelationSettingsBlock,
)
from eletechsup_modbus_library.const import SETTINGS_PRODUCT_ID
from eletechsup_modbus_library.errors import (
    UnsupportedOperationError,
    ValueOutOfRangeError,
)

from .const import (
    MAX_RETURN_TIME_MS,
    MAX_RETURN_TIME_STEPS,
    RETURN_TIME_STEP_MS,
    SLOW_MAX_RETURN_TIME_STEPS,
    SLOW_RESPONSE_MS,
    SLOW_RETURN_TIME_STEP_MS,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit
    from modbus_connection.model import Component

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["IOAXXSettingsBlock"]

#: How many timed reads the firmware detection takes.
DETECTION_READS: Final = 3

#: A pause between the detection reads: back-to-back frames make the transport
#: retry and add tens of milliseconds, which would hide the fast firmware.
DETECTION_PAUSE_S: Final = 0.01


class IOAXXSettingsBlock(RelationSettingsBlock, AutoReportSettingsBlock):
    """The settings of a 10IOAXX: relation, reporting and the firmware variant.

    Two firmwares share the register map. The fast one counts the answer delay
    in 1 ms steps up to 1000; the slow one in 40 ms steps up to 25, and any
    larger value clears the register. They answer a product read in about 16 ms
    and 116 ms, so the variant is detected by timing, without writing to the
    device. Both stop at 1000 ms, so the delay API is always in milliseconds.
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

    async def async_detect_firmware(self) -> str:
        """Time three product reads and remember which firmware answered.

        The slow firmware answers in 92-169 ms and the fast one in 12-62 ms
        (the upper ends include the transport overhead), so the median of three
        reads separates them with a margin. The pause before each read is longer
        than the configured message spacing, so the transport's own pacing wait
        does not land inside the measured interval and make a fast module look
        slow. Nothing is written: the detection must not change a setting of
        the device.
        """
        spacing_s = (self.message_spacing_ms or 0) / 1000
        samples: list[float] = []
        for _ in range(DETECTION_READS):
            await asyncio.sleep(spacing_s + DETECTION_PAUSE_S)
            started = time.monotonic()
            await self._unit.read_holding_registers(SETTINGS_PRODUCT_ID, 1)
            samples.append((time.monotonic() - started) * 1000)
        median = sorted(samples)[len(samples) // 2]
        slow = median > SLOW_RESPONSE_MS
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
        await self._ensure_firmware()
        if not 0 <= milliseconds <= MAX_RETURN_TIME_MS:
            raise ValueOutOfRangeError("return time", milliseconds, 0, MAX_RETURN_TIME_MS)
        steps = (2 * milliseconds + self._step_ms - 1) // (2 * self._step_ms)
        steps = min(steps, self._max_steps)
        await self._write("return_time", steps)
        return steps * self._step_ms
