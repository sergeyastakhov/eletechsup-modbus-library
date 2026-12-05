"""Model profiles of the original PTA9B01 family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannel, DeviceProfile

from .family import FAMILY_PTA9B01

__all__ = ["PROFILES"]

_CHANNELS: Final = (
    AnalogChannel(
        key="t",
        correction_key="t_correction",
        terminal="PT100",
        quantity="temperature",
        unit="°C",
        scale=0.1,
        signed=True,
    ),
    AnalogChannel(
        key="r",
        correction_key="r_correction",
        terminal="PT100",
        quantity="resistance",
        unit="Ω",
        scale=0.1,
    ),
)

PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_PTA9B01,
        model="PTA9B01",
        name="PTA9B01 1-channel PT100 reader",
        digital_inputs=0,
        digital_outputs=0,
        variants=("A", "B"),
        temperature_ranges=(("A", -20.0, 400.0), ("B", -20.0, 220.0)),
        analog_inputs=_CHANNELS,
    ),
)
