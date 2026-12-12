"""The device object: one Modbus unit over the blocks of a family."""

from __future__ import annotations

from typing import TYPE_CHECKING

from modbus_connection.exceptions import ModbusError

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit
    from modbus_connection.model import Raw

    from .blocks import Block, Blocks
    from .profiles import DeviceProfile

__all__ = ["EletechsupDevice"]


class EletechsupDevice:
    """A single Eletechsup module on the bus.

    The object never opens a connection: it runs on the Modbus unit it is given,
    so the transport stays with the caller. It also carries no register addresses
    of its own: the family's build function decides which blocks exist, and a
    block the family does not have is ``None`` rather than a stub.
    """

    def __init__(self, unit: ModbusUnit, profile: DeviceProfile) -> None:
        """Bind the object to a unit and build the blocks of its family."""
        self.modbus_unit = unit
        self._profile = profile
        self._blocks = profile.family.build(unit, profile)
        self.digital = self._blocks.digital
        self.analog = self._blocks.analog
        self.pwm = self._blocks.pwm
        self.settings = self._blocks.settings
        self.service = self._blocks.service

    @property
    def profile(self) -> DeviceProfile:
        """The model profile this object serves."""
        return self._profile

    @property
    def blocks(self) -> Blocks:
        """The blocks the family built."""
        return self._blocks

    async def async_update(self, *blocks: Block) -> None:
        """Read every block, or only the ones passed.

        A block that fails does not stop the others: each is read on its own, and
        the first error is raised afterwards, so one dead window does not hide
        the values of its neighbours.
        """
        first: ModbusError | None = None
        for block in blocks or self._blocks.present():
            if not block.polled:
                continue
            try:
                await block.async_update()
            except ModbusError as err:
                if first is None:
                    first = err
        if first is not None:
            raise first

    async def async_read_raw(self, *blocks: Block) -> Raw:
        """Read the raw registers of the blocks without touching cached values.

        The registers are read straight from the blocks, so a dump taken for
        diagnostics does not replace the values the entities are showing and does
        not notify listeners.
        """
        raw: Raw = {}
        for block in blocks or self._blocks.present():
            for space, values in (await block.async_read_raw()).items():
                raw.setdefault(space, {}).update(values)
        return raw
