"""Model profiles of the N4VIA02 family: the three current ranges."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannel, DeviceProfile

from .family import FAMILY_N4VIA02

__all__ = ["PROFILES"]


def _channels(full_scale_ma: float) -> tuple[AnalogChannel, ...]:
    """Return the four channels in register order: both currents, both voltages."""
    return (
        AnalogChannel(
            key="current_1",
            terminal="I1-/O1-",
            quantity="current",
            unit="mA",
            signed=True,
            minimum=0.0,
            maximum=full_scale_ma,
        ),
        AnalogChannel(
            key="current_2",
            terminal="I2-/O2-",
            quantity="current",
            unit="mA",
            signed=True,
            minimum=0.0,
            maximum=full_scale_ma,
        ),
        AnalogChannel(
            key="voltage_1",
            terminal="I1±",
            quantity="voltage",
            unit="V",
            scale=0.01,
            minimum=0.0,
            maximum=30.0,
        ),
        AnalogChannel(
            key="voltage_2",
            terminal="I2±",
            quantity="voltage",
            unit="V",
            scale=0.01,
            minimum=0.0,
            maximum=30.0,
        ),
    )


PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_N4VIA02,
        model="N4VIA02 1 A",
        name="N4VIA02 two-channel voltage and current meter, 0-1 A",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(1000.0),
    ),
    DeviceProfile(
        family=FAMILY_N4VIA02,
        model="N4VIA02 2 A",
        name="N4VIA02 two-channel voltage and current meter, 0-2 A",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(2000.0),
    ),
    DeviceProfile(
        family=FAMILY_N4VIA02,
        model="N4VIA02 5 A",
        name="N4VIA02 two-channel voltage and current meter, 0-5 A",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=_channels(5000.0),
    ),
)
