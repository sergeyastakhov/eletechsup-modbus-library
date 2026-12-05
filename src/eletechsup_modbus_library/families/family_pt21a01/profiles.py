"""Model profiles of the PT21A01/PT22B01 family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannel, DeviceProfile

from .family import FAMILY_PT21A01

__all__ = ["PROFILES"]

_CHANNELS: Final = (
    AnalogChannel(
        key="t",
        terminal="PT100",
        quantity="temperature",
        unit="°C",
        scale=0.1,
        signed=True,
    ),
    AnalogChannel(
        key="r",
        terminal="PT100",
        quantity="resistance",
        unit="Ω",
        scale=0.1,
    ),
)

PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_PT21A01,
        model="PT21A01",
        name="PT21A01 1-channel PT100 reader with terminals",
        digital_inputs=0,
        digital_outputs=0,
        variants=("A", "B"),
        temperature_ranges=(("A", -40.0, 220.0), ("B", -40.0, 500.0)),
        analog_inputs=_CHANNELS,
    ),
    DeviceProfile(
        family=FAMILY_PT21A01,
        model="PT22B01",
        name="PT22B01 1-channel PT100 reader without terminals",
        digital_inputs=0,
        digital_outputs=0,
        variants=("A", "B"),
        temperature_ranges=(("A", -40.0, 220.0), ("B", -40.0, 500.0)),
        analog_inputs=_CHANNELS,
    ),
)
