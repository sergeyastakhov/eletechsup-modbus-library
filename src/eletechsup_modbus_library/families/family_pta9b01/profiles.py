"""Model profiles of the original PTA9B01 family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannelSpec, DeviceProfile

from .family import FAMILY_PTA9B01

__all__ = ["PROFILES"]

#: Each documented range is a profile of its own; the limits live on the
#: temperature channel.
RANGES: Final[dict[str, tuple[float, float]]] = {
    "A": (-20.0, 400.0),
    "B": (-20.0, 220.0),
}


def _channels(minimum: float, maximum: float) -> tuple[AnalogChannelSpec, ...]:
    """Return the two channels of one range version."""
    return (
        AnalogChannelSpec(
            key="t",
            correction_key="t_correction",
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
            correction_key="r_correction",
            terminal="P",
            quantity="resistance",
            unit="Ω",
            scale=0.1,
        ),
    )


PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_PTA9B01,
        model="PTA9B01 A",
        name="PTA9B01 1-channel PT100 reader, range A",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(*RANGES["A"]),
    ),
    DeviceProfile(
        family=FAMILY_PTA9B01,
        model="PTA9B01 B",
        name="PTA9B01 1-channel PT100 reader, range B",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(*RANGES["B"]),
    ),
)
