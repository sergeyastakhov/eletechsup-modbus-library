"""Register map of the RYR family: relay masks, commands and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from eletechsup_modbus_library.blocks import MAX_SINGLE_WORD_OUTPUTS, Blocks, SettingsBlock

from .blocks import RyrDigitalBlock
from .components import RYRSettings, RYRState16, RYRState32

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the digital and settings blocks of an RYR model."""
    state = (
        RYRState32(unit) if profile.digital_outputs > MAX_SINGLE_WORD_OUTPUTS else RYRState16(unit)
    )
    settings = SettingsBlock(unit, profile, RYRSettings(unit))
    return Blocks(
        digital=RyrDigitalBlock(unit, profile, state),
        settings=settings,
    )
