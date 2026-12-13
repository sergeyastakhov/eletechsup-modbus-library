"""Settings block of the R4D7G04 family: relation mode and two report periods."""

from __future__ import annotations

from eletechsup_modbus_library.blocks import (
    DualAutoReportSettingsBlock,
    RelationSettingsBlock,
)

__all__ = ["R4D7G04SettingsBlock"]


class R4D7G04SettingsBlock(RelationSettingsBlock, DualAutoReportSettingsBlock):
    """The settings of an R4D7G04: outputs follow inputs, analog and discrete report apart."""
