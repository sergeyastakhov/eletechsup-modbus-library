"""Model profiles of the N4DAC02 family: one board with two voltage outputs."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import AnalogOutputSpec, DeviceProfile

from .family import FAMILY_N4DAC02

__all__ = ["PROFILES"]


def _outputs() -> tuple[AnalogOutputSpec, ...]:
    """Return the two outputs in register order with the tested word limits."""
    return (
        AnalogOutputSpec(
            key="out_1",
            terminal="O1",
            minimum=0.05,
            maximum=5.40,
            scale=0.01,
        ),
        AnalogOutputSpec(
            key="out_2",
            terminal="O2",
            minimum=0.10,
            maximum=10.25,
            scale=0.01,
        ),
    )


PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_N4DAC02,
        model="N4DAC02",
        name="N4DAC02 two-channel voltage output",
        digital_inputs=0,
        digital_outputs=0,
        analog_outputs=_outputs(),
    ),
)
