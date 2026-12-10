"""Facts shared by the RYR family package."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.const import HOLDING_FACTORY_RESET

RYR_FAMILY_KEY: Final = "ryr"

#: The high half of the relay mask, on models with more than 16 channels.
RYR_OUTPUTS_HIGH: Final = 0x0081

#: Up to this many outputs fit in the single mask register at 0x0080.
RYR_MAX_SINGLE_MASK_OUTPUTS: Final = 16

#: The settings block starts at the reset register and ends at parity.
RYR_SETTINGS_START: Final = HOLDING_FACTORY_RESET
RYR_SETTINGS_COUNT: Final = 5

#: The return-time register counts 40 ms steps and documents 0..25 of them.
RYR_RETURN_TIME_STEP_MS: Final = 40
RYR_MAX_RETURN_TIME_STEPS: Final = 25

#: A delayed command carries its delay in the low byte.
RYR_MAX_DELAY_SECONDS: Final = 255

__all__ = [
    "RYR_FAMILY_KEY",
    "RYR_MAX_DELAY_SECONDS",
    "RYR_MAX_RETURN_TIME_STEPS",
    "RYR_MAX_SINGLE_MASK_OUTPUTS",
    "RYR_OUTPUTS_HIGH",
    "RYR_RETURN_TIME_STEP_MS",
    "RYR_SETTINGS_COUNT",
    "RYR_SETTINGS_START",
]
