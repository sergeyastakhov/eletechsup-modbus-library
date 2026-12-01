"""Constants of the Eletechsup Modbus protocol."""

from __future__ import annotations

from enum import IntEnum, StrEnum
from typing import Final

MANUFACTURER: Final = "Eletechsup"
FAMILY_10IOAXX_KEY: Final = "10ioaxx"

HOLDING_OUTPUTS: Final = 0x0080
HOLDING_INPUTS: Final = 0x0090

HOLDING_SETTINGS_START: Final = 0x00F7
HOLDING_SETTINGS_COUNT: Final = 9
HOLDING_PRODUCT_ID: Final = 0x00F7
HOLDING_AUTO_REPORT: Final = 0x00F8
HOLDING_RELATION: Final = 0x00FA
HOLDING_FACTORY_RESET: Final = 0x00FB
HOLDING_RETURN_TIME: Final = 0x00FC
HOLDING_ADDRESS: Final = 0x00FD
HOLDING_BAUDRATE: Final = 0x00FE
HOLDING_PARITY: Final = 0x00FF

COIL_OUTPUT_START: Final = 0x0000

#: The Modbus address field is one byte, so 247 is the highest valid address.
MAX_MODBUS_ADDRESS: Final = 247
MAX_AUTO_REPORT_SECONDS: Final = 255

#: The widest answer-delay register the library knows about: one byte of family steps.
MAX_RETURN_TIME_STEPS: Final = 255

#: Older name of :data:`MAX_RETURN_TIME_STEPS`; the value counts steps, not milliseconds.
MAX_RETURN_TIME_MS: Final = MAX_RETURN_TIME_STEPS

#: A wider register than one byte is possible, so a family may declare more steps.
MAX_RETURN_TIME_LIMIT: Final = 0xFFFF
FACTORY_RESET_VALUE: Final = 0
SIGN_BIT: Final = 0x8000
WORD_MODULUS: Final = 0x10000


class RelationMode(IntEnum):
    """Documented relation between inputs and outputs (register 0x00FA)."""

    UNRELATED = 0
    SELF_LOCKING = 1
    INTERLOCKING = 2
    MOMENTARY = 3
    INTERLOCKING_PAIR = 4
    OUTPUT_FOLLOWS_INPUT = 5


class CorrectionKind(StrEnum):
    """How a measured value is corrected."""

    #: The device stores a multiplier: 1000 means no correction, 1250 means +25 %,
    #: 800 means -20 %. The reading is multiplied by the coefficient before use.
    COEFFICIENT = "coefficient"
    #: The device stores the true value itself, not a multiplier: to correct a reading of
    #: 11.60 V to 12.00 V the caller writes 1200. Such registers are usually write-only,
    #: so a write cannot be confirmed by reading it back.
    ABSOLUTE = "absolute"


class Parity(IntEnum):
    """Serial parity code used by the settings register."""

    NONE = 0
    ODD = 1
    EVEN = 2


BAUDRATES: Final[dict[int, int]] = {
    0: 1200,
    1: 2400,
    2: 4800,
    3: 9600,
    4: 19200,
    5: 38400,
    6: 57600,
    7: 115200,
}
BAUDRATE_CODES: Final[dict[int, int]] = {rate: code for code, rate in BAUDRATES.items()}

DEFAULT_PARITY_CODES: Final[dict[str, int]] = {"N": 0, "O": 1, "E": 2}
