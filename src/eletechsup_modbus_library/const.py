"""Constants of the Eletechsup Modbus protocol: registers, codes and bounds."""

from __future__ import annotations

from enum import IntEnum
from typing import Final

MANUFACTURER: Final = "Eletechsup"

#: Output and input masks shared by the families whose state is a mask register.
OUTPUT_MASK_REGISTER: Final = 0x0080
INPUT_MASK_REGISTER: Final = 0x0090

#: The settings fields every family with a service block shares. The window
#: start and the auto-report and relation registers are family facts and live
#: in each family's ``const.py``.
SETTINGS_PRODUCT_ID: Final = 0x00F7
SETTINGS_FACTORY_RESET: Final = 0x00FB
SETTINGS_RETURN_TIME: Final = 0x00FC
SETTINGS_ADDRESS: Final = 0x00FD
SETTINGS_BAUDRATE: Final = 0x00FE
SETTINGS_PARITY: Final = 0x00FF

#: The first output register: a coil or a command word, depending on the family.
OUTPUT_REGISTER_START: Final = 0x0000

#: The highest address a supported device declares: some devices document 1-254,
#: others 248. A family still declares its own narrower range.
MAX_MODBUS_ADDRESS: Final = 254

#: A unit id is one byte. 0 is the standard broadcast; 0xFF is reserved by the
#: specification and used by some devices as a special reset address.
MAX_UNIT_ID: Final = 0xFF
MAX_AUTO_REPORT_SECONDS: Final = 255

#: The largest inter-frame pause a caller may ask the transport for.
MAX_MESSAGE_SPACING_MS: Final = 60_000

#: The widest answer-delay register the library knows about. Each family declares
#: its own limit in its ``const.py``: 25 steps of 40 ms, 255 or 1000 steps of 1 ms.
MAX_RETURN_TIME_STEPS_LIMIT: Final = 0xFFFF
FACTORY_RESET_VALUE: Final = 0
MAX_WORD: Final = 0xFFFF
WORD_SIGN_BIT: Final = 0x8000
WORD_MODULUS: Final = 0x10000


class RelationMode(IntEnum):
    """Documented relation between inputs and outputs (register 0x00FA)."""

    UNRELATED = 0
    SELF_LOCKING = 1
    INTERLOCKING = 2
    MOMENTARY = 3
    INTERLOCKING_PAIR = 4
    OUTPUT_FOLLOWS_INPUT = 5


class Parity(IntEnum):
    """Serial parity code used by the settings register."""

    NONE = 0
    ODD = 1
    EVEN = 2


BAUDRATE_BY_CODE: Final[dict[int, int]] = {
    0: 1200,
    1: 2400,
    2: 4800,
    3: 9600,
    4: 19200,
    5: 38400,
    6: 57600,
    7: 115200,
}
CODE_BY_BAUDRATE: Final[dict[int, int]] = {rate: code for code, rate in BAUDRATE_BY_CODE.items()}
MAX_BAUDRATE_CODE: Final = 7
MAX_PARITY_CODE: Final = 2

DEFAULT_PARITY_CODES: Final[dict[str, int]] = {"N": 0, "O": 1, "E": 2}
