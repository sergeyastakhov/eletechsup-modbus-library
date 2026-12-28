"""Facts of the N4DAC02 family: map, limits and link defaults."""

from __future__ import annotations

from typing import Final

FAMILY_KEY: Final = "n4dac02"
MAX_ADDRESS: Final = 254
RESET_CODE: Final = 5
OUTPUT_START: Final = 0x0000
OUTPUT_END: Final = 0x0001
COEFFICIENT_START: Final = 0x0007
COEFFICIENT_END: Final = 0x0008
SETTINGS_START: Final = 0x000E
SETTINGS_END: Final = 0x000F
RETURN_TIME_STEP_MS: Final = 1
MAX_RETURN_TIME_STEPS: Final = 255
