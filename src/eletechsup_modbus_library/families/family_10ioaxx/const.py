"""Facts of this family: the answer-delay step and limit."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.const import SETTINGS_PRODUCT_ID

FAMILY_KEY: Final = "10ioaxx"

#: The fast firmware counts answer-delay steps of this many milliseconds.
RETURN_TIME_STEP_MS: Final = 1

#: The fast firmware accepts up to this many steps; 1001 clears the register.
MAX_RETURN_TIME_STEPS: Final = 1000

#: The slow firmware counts 40 ms steps and stops at 25; 26 clears the register.
SLOW_RETURN_TIME_STEP_MS: Final = 40
SLOW_MAX_RETURN_TIME_STEPS: Final = 25

#: Writing this many steps separates the firmwares: the fast one keeps 26, the
#: slow one clears the register to 0. A value above the slow limit is already fast.
FIRMWARE_PROBE_RETURN_TIME: Final = 26

#: Both firmwares stop at the same delay in milliseconds: 25 * 40 = 1000 * 1.
MAX_RETURN_TIME_MS: Final = 1000

#: The service window of this family, read as one request.
WINDOW_START: Final = SETTINGS_PRODUCT_ID
WINDOW_COUNT: Final = 9
AUTO_REPORT_REGISTER: Final = 0x00F8
RELATION_REGISTER: Final = 0x00FA
