"""Settings block of the 10IOAXX family: relation mode and periodic reporting."""

from __future__ import annotations

from eletechsup_modbus_library.blocks import (
    AutoReportSettingsBlock,
    RelationSettingsBlock,
)

__all__ = ["IOAXXSettingsBlock"]


class IOAXXSettingsBlock(RelationSettingsBlock, AutoReportSettingsBlock):
    """The settings of a 10IOAXX: outputs follow inputs, values report periodically."""
