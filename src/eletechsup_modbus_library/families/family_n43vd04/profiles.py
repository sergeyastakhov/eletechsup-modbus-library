"""Model profiles of the N43VD04 family: the three voltage ranges."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannelSpec, DeviceProfile

from .family import FAMILY_N43VD04

__all__ = ["PROFILES"]


def _channels(maximum: float) -> tuple[AnalogChannelSpec, ...]:
    """Return four voltage channels in register order."""
    return tuple(
        AnalogChannelSpec(
            key=f"voltage_{number}",
            terminal=f"V{number}",
            quantity="voltage",
            unit="V",
            scale=0.01,
            minimum=0.0,
            maximum=maximum,
        )
        for number in range(1, 5)
    )


PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_N43VD04,
        model="N43VD04 5 V",
        name="N43VD04 four-channel voltage meter, 0-5 V",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(5.0),
    ),
    DeviceProfile(
        family=FAMILY_N43VD04,
        model="N43VD04 10 V",
        name="N43VD04 four-channel voltage meter, 0-10 V",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(10.0),
    ),
    DeviceProfile(
        family=FAMILY_N43VD04,
        model="N43VD04 20 V",
        name="N43VD04 four-channel voltage meter, 0-20 V",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(20.0),
    ),
)
