"""Model profiles of the PTDNC04 family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannel, DeviceProfile

from .family import FAMILY_PTDNC04

__all__ = ["PROFILES"]

#: Each documented range is a profile of its own; the sensor type remains a
#: variant of that profile.
RANGES: Final[dict[str, tuple[float, float]]] = {
    "A": (-40.0, 220.0),
    "B": (-40.0, 500.0),
}

_TEMPERATURE_SCALES: Final = ((0, 0.1), (1, 0.01))


def _channels(minimum: float, maximum: float) -> tuple[AnalogChannel, ...]:
    """Return the eight channels of one range version."""
    return tuple(
        channel
        for index in range(4)
        for channel in (
            AnalogChannel(
                key=f"t{index}",
                terminal=f"P{index + 1}",
                quantity="temperature",
                unit="°C",
                scale=0.1,
                signed=True,
                minimum=minimum,
                maximum=maximum,
                scale_setting="resolution",
                scale_values=_TEMPERATURE_SCALES,
            ),
            AnalogChannel(
                key=f"r{index}",
                terminal=f"P{index + 1}",
                quantity="resistance",
                unit="Ω",
                scale=0.1,
            ),
        )
    )


PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_PTDNC04,
        model="PTDNC04 A",
        name="PTDNC04 4-channel PT100/PT1000 reader, range A",
        digital_inputs=0,
        digital_outputs=0,
        variants=("PT100", "PT1000"),
        analog_inputs=_channels(*RANGES["A"]),
    ),
    DeviceProfile(
        family=FAMILY_PTDNC04,
        model="PTDNC04 B",
        name="PTDNC04 4-channel PT100/PT1000 reader, range B",
        digital_inputs=0,
        digital_outputs=0,
        variants=("PT100", "PT1000"),
        analog_inputs=_channels(*RANGES["B"]),
    ),
)
