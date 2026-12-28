"""Register map of the PWM8A04 family: frequencies, duty cycles and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import Blocks, PwmOutputBlock, SettingsBlock

from .components import PWM8A04Duties, PWM8A04Frequencies, PWM8A04Settings

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the PWM and settings blocks of a PWM8A04."""
    settings = SettingsBlock(unit, profile, PWM8A04Settings(unit))
    return Blocks(
        pwm_outputs=PwmOutputBlock(
            unit,
            profile,
            PWM8A04Frequencies(unit),
            PWM8A04Duties(unit),
        ),
        settings=settings,
    )
