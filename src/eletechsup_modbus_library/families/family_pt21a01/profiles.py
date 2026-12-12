"""Model profiles of the PT21A01/PT22B01 family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannelSpec, DeviceProfile

from .family import FAMILY_PT21A01

__all__ = ["PROFILES"]

#: Each documented range is a profile of its own, so the limits live on the
#: temperature channel instead of a table keyed by a variant.
RANGES: Final[dict[str, tuple[float, float]]] = {
    "A": (-40.0, 220.0),
    "B": (-40.0, 500.0),
}


def _channels(minimum: float, maximum: float) -> tuple[AnalogChannelSpec, ...]:
    """Return the two channels of one range version."""
    return (
        AnalogChannelSpec(
            key="t",
            terminal="P",
            quantity="temperature",
            unit="°C",
            scale=0.1,
            signed=True,
            minimum=minimum,
            maximum=maximum,
        ),
        AnalogChannelSpec(
            key="r",
            terminal="P",
            quantity="resistance",
            unit="Ω",
            scale=0.1,
        ),
    )


PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_PT21A01,
        model="PT21A01 A",
        name="PT21A01 1-channel PT100 reader with terminals, range A",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(*RANGES["A"]),
    ),
    DeviceProfile(
        family=FAMILY_PT21A01,
        model="PT21A01 B",
        name="PT21A01 1-channel PT100 reader with terminals, range B",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(*RANGES["B"]),
    ),
    DeviceProfile(
        family=FAMILY_PT21A01,
        model="PT22B01 A",
        name="PT22B01 1-channel PT100 reader without terminals, range A",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(*RANGES["A"]),
    ),
    DeviceProfile(
        family=FAMILY_PT21A01,
        model="PT22B01 B",
        name="PT22B01 1-channel PT100 reader without terminals, range B",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(*RANGES["B"]),
    ),
)
