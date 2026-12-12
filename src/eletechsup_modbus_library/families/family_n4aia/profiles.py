"""Model profiles of the N4AIA family: 8, 16 and 24 analog inputs."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannelSpec, DeviceProfile

from .family import FAMILY_N4AIA

__all__ = ["PROFILES"]


def _current_channels(count: int) -> tuple[AnalogChannelSpec, ...]:
    """Return current channels in register order, keyed by channel number."""
    return tuple(
        AnalogChannelSpec(
            key=f"current_{number}",
            terminal=f"I{number}",
            quantity="current",
            unit="mA",
            scale=0.01,
            minimum=0.0,
            maximum=20.0,
        )
        for number in range(1, count + 1)
    )


def _voltage_channels(count: int) -> tuple[AnalogChannelSpec, ...]:
    """Return 0-30 V channels in register order, keyed by channel number."""
    return tuple(
        AnalogChannelSpec(
            key=f"voltage_{number}",
            terminal=f"V{number}+",
            quantity="voltage",
            unit="V",
            scale=0.01,
            minimum=0.0,
            maximum=30.0,
        )
        for number in range(1, count + 1)
    )


PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_N4AIA,
        model="N4AIA08",
        name="N4AIA08 eight-channel 0-20 mA input",
        digital_inputs=0,
        digital_outputs=0,
        product_ids=(2508,),
        analog_inputs=_current_channels(8),
    ),
    DeviceProfile(
        family=FAMILY_N4AIA,
        model="N4AIB16",
        name="N4AIB16 fifteen current and one voltage input",
        digital_inputs=0,
        digital_outputs=0,
        product_ids=(2516,),
        analog_inputs=_current_channels(15) + _voltage_channels(1),
    ),
    DeviceProfile(
        family=FAMILY_N4AIA,
        model="N4AIC24",
        name="N4AIC24 twenty-two current and two voltage inputs",
        digital_inputs=0,
        digital_outputs=0,
        product_ids=(2524,),
        analog_inputs=_current_channels(22) + _voltage_channels(2),
    ),
)
