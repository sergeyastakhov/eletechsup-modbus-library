"""Model profiles of the PTDNC04 family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannel, DeviceProfile

from .family import FAMILY_PTDNC04

__all__ = ["PROFILES"]

_TEMPERATURE_SCALES: Final = ((0, 0.1), (1, 0.01))

_CHANNELS: Final = tuple(
    channel
    for index in range(4)
    for channel in (
        AnalogChannel(
            key=f"t{index}",
            terminal=f"CH{index}",
            quantity="temperature",
            unit="°C",
            scale=0.1,
            signed=True,
            scale_setting="resolution",
            scale_values=_TEMPERATURE_SCALES,
        ),
        AnalogChannel(
            key=f"r{index}",
            terminal=f"CH{index}",
            quantity="resistance",
            unit="Ω",
            scale=0.1,
        ),
    )
)

PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_PTDNC04,
        model="PTDNC04",
        name="PTDNC04 4-channel PT100/PT1000 reader",
        digital_inputs=0,
        digital_outputs=0,
        variants=("A", "B"),
        sensor_types=("PT100", "PT1000"),
        temperature_ranges=(("A", -40.0, 220.0), ("B", -40.0, 500.0)),
        analog_inputs=_CHANNELS,
    ),
)
