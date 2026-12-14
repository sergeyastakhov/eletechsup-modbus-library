"""Facts of this family: the answer-delay step and limit."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.const import SETTINGS_PRODUCT_ID

FAMILY_KEY: Final = "25io"

#: The answer-delay register counts steps of this many milliseconds.
RETURN_TIME_STEP_MS: Final = 1

#: The family's own limit in steps; a value above it is refused before a frame.
MAX_RETURN_TIME_STEPS: Final = 255

#: The service window of this family, read as one request.
WINDOW_START: Final = SETTINGS_PRODUCT_ID
WINDOW_COUNT: Final = 9
AUTO_REPORT_REGISTER: Final = 0x00F8
RELATION_REGISTER: Final = 0x00FA
