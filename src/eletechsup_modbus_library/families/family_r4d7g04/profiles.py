"""Model profiles of the R4D7G04 family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannelSpec, DeviceProfile

from .family import FAMILY_R4D7G04

__all__ = ["PROFILES"]

PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_R4D7G04,
        model="R4D7G04",
        name="R4D7G04 4-relay / 2-input / 3-analog RS485 controller",
        digital_inputs=2,
        digital_outputs=4,
        analog_inputs=(
            AnalogChannelSpec(
                key="i1",
                terminal="I1",
                quantity="current",
                unit="mA",
                scale=0.01,
                maximum=20,
            ),
            AnalogChannelSpec(
                key="v1",
                terminal="V1",
                quantity="voltage",
                unit="V",
                scale=0.01,
                maximum=10,
            ),
            AnalogChannelSpec(
                key="v2",
                terminal="V2",
                quantity="voltage",
                unit="V",
                scale=0.01,
                maximum=24,
            ),
        ),
    ),
)
