"""Description of the PTDNC04 family."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.const import CorrectionKind, ResetStyle
from eletechsup_modbus_library.families.base import DeviceFamily

from .layout import PTDNC04Layout

__all__ = ["FAMILY_PTDNC04"]

FAMILY_PTDNC04_KEY: Final = "ptdnc04"


#: The PTDNC04 line: four channels, a settings block at 0x00F3, a resolution
#: register and absolute write-only corrections. Reset targets the module address.
FAMILY_PTDNC04: Final = DeviceFamily(
    key=FAMILY_PTDNC04_KEY,
    name="PTDNC04",
    layout=PTDNC04Layout,
    min_address=1,
    max_address=247,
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
