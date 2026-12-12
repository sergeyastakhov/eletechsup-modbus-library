"""Model profiles of the PWM8A04 family: one board, three PWM channels."""

from __future__ import annotations

from typing import Final

from eletechsup_modbus_library.profiles import DeviceProfile, PwmChannelSpec

from .components import MAX_DUTY, MAX_FREQUENCY
from .family import FAMILY_PWM8A04

__all__ = ["PROFILES"]


def _channels() -> tuple[PwmChannelSpec, ...]:
    """Return the three PWM channels in register order."""
    return tuple(
        PwmChannelSpec(
            key=f"pwm_{number}",
            terminal=f"P{number}",
            frequency_min=0,
            frequency_max=MAX_FREQUENCY,
            duty_min=0,
            duty_max=MAX_DUTY,
        )
        for number in range(1, 4)
    )


PROFILES: Final[tuple[DeviceProfile, ...]] = (
    DeviceProfile(
        family=FAMILY_PWM8A04,
        model="PWM8A04",
        name="PWM8A04 three-channel PWM generator",
        digital_inputs=0,
        digital_outputs=0,
        pwm_channels=_channels(),
    ),
)
