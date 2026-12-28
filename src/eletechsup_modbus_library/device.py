"""The device object: one Modbus unit over the blocks of a family."""

from __future__ import annotations

from typing import TYPE_CHECKING

from modbus_connection.exceptions import ModbusError

from .const import MAX_MESSAGE_SPACING_MS

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit
    from modbus_connection.model import Raw

    from .blocks import Block, Blocks
    from .profiles import DeviceProfile

__all__ = ["EletechsupDevice"]


def _check_message_spacing(milliseconds: object) -> int:
    """Reject a spacing the transport could not use."""
    if isinstance(milliseconds, bool) or not isinstance(milliseconds, int):
        message = f"expected message spacing in milliseconds, got {milliseconds!r}"
        raise ValueError(message)
    if not 0 <= milliseconds <= MAX_MESSAGE_SPACING_MS:
        message = f"message spacing {milliseconds} is outside 0..{MAX_MESSAGE_SPACING_MS}"
        raise ValueError(message)
    return milliseconds


class EletechsupDevice:
    """A single Eletechsup module on the bus.

    The object never opens a connection: it runs on the Modbus unit it is given,
    so the transport stays with the caller. It also carries no register addresses
    of its own: the family's build function decides which blocks exist, and a
    block the family does not have is ``None`` rather than a stub.
    """

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        *,
        message_spacing_ms: int | None = None,
    ) -> None:
        """Bind the object to a unit and build the blocks of its family."""
        self.modbus_unit = unit
        self._profile = profile
        self._message_spacing_ms: int | None = None
        self._blocks = profile.family.build(unit, profile)
        if message_spacing_ms is not None:
            self.set_message_spacing(message_spacing_ms)
        self.digital = self._blocks.digital
        self.analog_inputs = self._blocks.analog_inputs
        self.pwm_outputs = self._blocks.pwm_outputs
        self.analog_outputs = self._blocks.analog_outputs
        self.settings = self._blocks.settings
        self.service = self._blocks.service

    @property
    def profile(self) -> DeviceProfile:
        """The model profile this object serves."""
        return self._profile

    @property
    def message_spacing_ms(self) -> int | None:
        """The inter-frame pause the caller asked for, or ``None`` when not set."""
        return self._message_spacing_ms

    def set_message_spacing(self, milliseconds: int) -> None:
        """Pause the link around this unit's requests, in milliseconds.

        The pause is a transport setting, not a device register: it is passed
        to the unit's ``set_message_spacing`` in seconds. ``None`` is only the
        constructor default, which leaves the transport untouched; pass ``0``
        to remove a previously set pause.
        """
        value = _check_message_spacing(milliseconds)
        self.modbus_unit.set_message_spacing(value / 1000)
        self._message_spacing_ms = value
        if self._blocks.settings is not None:
            self._blocks.settings.message_spacing_ms = value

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
