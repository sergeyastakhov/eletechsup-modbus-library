"""The layout contract: what a family's register map must provide.

A layout is behaviour, not a label: it decides which components exist, how
state is read and how an output is written. Each family ships its own layout in
``families/<family>/layout.py``; this module keeps only the shared contract.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from .errors import UnsupportedOperationError

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit
    from modbus_connection.model import Component

    from .commands import ControlCommand
    from .profiles import DeviceProfile


class Layout(ABC):
    """Register map semantics of one family.

    The device object does not know which registers its layout uses: it asks
    the layout for the components to poll and lets the layout write outputs.
    """

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        variant: str | None = None,
    ) -> None:
        """Keep the unit, the profile and the chosen hardware variant."""
        self._unit = unit
        self._profile = profile
        self._variant = variant

    @property
    def variant(self) -> str | None:
        """The hardware variant this layout is bound to, if the family has any."""
        return self._variant

    @abstractmethod
    def state_component(self) -> Component | None:
        """Return the component that holds the readable state, if there is one."""

    @abstractmethod
    def settings_component(self) -> Component | None:
        """Return the settings block component, if the family has one."""

    def analog_component(self) -> Component | None:
        """Return the analog input block, if the family has one."""
        return None

    def corrections_component(self) -> Component | None:
        """Return the analog correction block, if the family has one."""
        return None

    @abstractmethod
    async def write_digital_output(self, channel: int, *, on: bool) -> None:
        """Switch one digital output using the family's write form."""

    @abstractmethod
    async def write_digital_outputs_mask(self, mask: int) -> None:
        """Write every digital output at once, if the family allows it."""

    async def send_channel_command(
        self,
        channel: int,  # noqa: ARG002
        command: ControlCommand,  # noqa: ARG002
        *,
        delay_seconds: int | None = None,  # noqa: ARG002
    ) -> None:
        """Send a command to one channel, if the family has command registers."""
        raise UnsupportedOperationError(self._profile.model, "channel command")

    async def send_global_command(self, command: ControlCommand) -> None:  # noqa: ARG002
        """Send an all-on or all-off command, if the family has one."""
        raise UnsupportedOperationError(self._profile.model, "global command")


__all__ = ["Layout"]
