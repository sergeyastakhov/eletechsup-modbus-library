"""Description of the N4VIA02 family: two voltage and current channels."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.const import CorrectionKind, ResetStyle
from eletechsup_modbus_library.families.base import DeviceFamily

from .layout import N4VIA02Layout

__all__ = ["FAMILY_N4VIA02"]

FAMILY_N4VIA02_KEY: Final = "n4via02"

#: The N4VIA02 line: currents in one block, voltages in another, absolute
#: write-only calibration, a settings block at 0x00FA and an address-based reset
#: that applies only after a power cycle.
#:
#: The family has no Product ID and no serial number, so the current range
#: (0-1 A, 0-2 A, 0-5 A) is chosen by the caller from the board marking: the
#: shunt (`R100`, `R050`, `R020`) and the soldered jumper.
FAMILY_N4VIA02: Final = DeviceFamily(
    key=FAMILY_N4VIA02_KEY,
    name="N4VIA02",
    layout=N4VIA02Layout,
    min_address=1,
    max_address=254,
    parity_codes=MappingProxyType({"N": 0, "E": 1, "O": 2}),
    bus_delay_step_ms=1,
    max_return_time_steps=1000,
    address_writable=True,
    address_applies_immediately=True,
    has_product_id=False,
    reset_style=ResetStyle.FRAME,
    correction=CorrectionKind.ABSOLUTE,
    correction_readback=False,
)
