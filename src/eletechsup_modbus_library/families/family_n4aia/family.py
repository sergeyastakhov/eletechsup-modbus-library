"""Description of the N4AIA family: 8, 16 or 24 analog inputs."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from eletechsup_modbus_library.families.base import CorrectionKind, DeviceFamily, ResetStyle

from .const import FAMILY_KEY, MAX_RETURN_TIME_STEPS, RETURN_TIME_STEP_MS
from .layout import build

__all__ = ["FAMILY_N4AIA"]

#: The N4AIA line: FC04 measurements, coefficient correction applied by the
#: device, a writable address that applies immediately, 40 ms return-time steps
#: and a Product ID. All three reset paths found on the bench erase the
#: coefficients too, so the reset is not a harmless speed reset.
FAMILY_N4AIA: Final = DeviceFamily(
    key=FAMILY_KEY,
    name="N4AIA",
    build=build,
    min_address=1,
    max_address=248,
    parity_codes=MappingProxyType({"N": 0, "E": 1, "O": 2}),
    bus_delay_step_ms=RETURN_TIME_STEP_MS,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
    address_writable=True,
    address_applies_immediately=True,
    has_product_id=True,
    reset_style=ResetStyle.FRAME,
    correction=CorrectionKind.COEFFICIENT,
    correction_readback=True,
)
