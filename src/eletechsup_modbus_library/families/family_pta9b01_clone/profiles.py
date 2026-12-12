"""Model profile of the PTA9B01 clone family."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogChannelSpec, DeviceProfile

from .family import FAMILY_PTA9B01_CLONE

__all__ = ["PROFILES"]

PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_PTA9B01_CLONE,
        model="PTA9B01 clone",
        name="PTA9B01 clone 1-channel PT100 reader",
        digital_inputs=0,
        digital_outputs=0,
        analog_inputs=(
            AnalogChannelSpec(
                key="t",
                correction_key="t_correction",
                terminal="P",
                quantity="temperature",
                unit="°C",
                scale=0.1,
                signed=True,
            ),
            AnalogChannelSpec(
                key="r",
                correction_key="r_correction",
                terminal="P",
                quantity="resistance",
                unit="Ω",
                scale=0.1,
            ),
        ),
    ),
)
