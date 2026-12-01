"""Family descriptions: what is the same for every model of a product line."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from .const import (
    BAUDRATES,
    DEFAULT_PARITY_CODES,
    FAMILY_10IOAXX_KEY,
    MAX_MODBUS_ADDRESS,
    MAX_RETURN_TIME_LIMIT,
    MAX_RETURN_TIME_STEPS,
    CorrectionKind,
)
from .errors import UnknownLayoutError
from .layouts import Layout, MaskRegistersLayout

if TYPE_CHECKING:
    from collections.abc import Mapping

__all__ = ["FAMILY_10IOAXX", "DeviceFamily"]


@dataclass(frozen=True, slots=True)
class DeviceFamily:
    """Everything the library knows about a family of modules.

    A family is one register map, one set of link parameters and one kind of
    correction; its models differ in channel counts, product IDs and hardware
    variants. The profile of a model points at one of these, so the family facts
    are written once instead of repeated per model.
    """

    key: str
    name: str
    layout: type[Layout]
    min_address: int
    max_address: int
    baudrates: tuple[int, ...] = tuple(BAUDRATES.values())
    parity_codes: Mapping[str, int] = field(
        default_factory=lambda: MappingProxyType(dict(DEFAULT_PARITY_CODES))
    )
    bus_delay_step_ms: int = 1
    max_return_time_steps: int = MAX_RETURN_TIME_STEPS
    address_writable: bool = False
    bus_settings_need_power_cycle: bool = True
    has_service_block: bool = True
    correction: CorrectionKind | None = None

    def __post_init__(self) -> None:
        """Reject a family the library cannot serve."""
        if not isinstance(self.layout, type) or not issubclass(self.layout, Layout):
            raise UnknownLayoutError(self.layout)
        if set(self.parity_codes) != {"N", "O", "E"}:
            message = f"{self.key}: parity codes must define N, O and E"
            raise ValueError(message)
        if self.bus_delay_step_ms <= 0:
            message = f"{self.key}: return-time step must be positive"
            raise ValueError(message)
        if not 1 <= self.max_return_time_steps <= MAX_RETURN_TIME_LIMIT:
            message = (
                f"{self.key}: return-time limit {self.max_return_time_steps} "
                f"is outside 1..{MAX_RETURN_TIME_LIMIT} steps"
            )
            raise ValueError(message)
        if not self.baudrates:
            message = f"{self.key}: at least one baud rate is required"
            raise ValueError(message)
        unknown = sorted(set(self.baudrates) - set(BAUDRATES.values()))
        if unknown:
            message = f"{self.key}: baud rates outside the code table: {unknown}"
            raise ValueError(message)
        if not 1 <= self.min_address <= self.max_address <= MAX_MODBUS_ADDRESS:
            message = (
                f"{self.key}: address range {self.min_address}..{self.max_address} "
                f"is outside 1..{MAX_MODBUS_ADDRESS}"
            )
            raise ValueError(message)


#: The 10IOAXX line: mask registers, DIP-switch address, 1 ms return-time step.
#: The 0..255 delay range is the one the live modules showed, not the 0..25 the
#: manufacturer's document promises.
FAMILY_10IOAXX: Final = DeviceFamily(
    key=FAMILY_10IOAXX_KEY,
    name="10IOAXX",
    layout=MaskRegistersLayout,
    min_address=1,
    max_address=63,
    max_return_time_steps=MAX_RETURN_TIME_STEPS,
)
