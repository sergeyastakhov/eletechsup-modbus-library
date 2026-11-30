"""Profile types: what a model is and how its values decode."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

from .const import (
    BAUDRATES,
    DEFAULT_PARITY_CODES,
    SIGN_BIT,
    WORD_MODULUS,
    CorrectionKind,
)
from .errors import UnknownLayoutError, UnknownVariantError
from .layouts import Layout

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class AnalogChannel:
    """One measured channel: what it measures and how to decode a raw word."""

    quantity: str
    unit: str
    scale: float = 1.0
    signed: bool = False

    def decode(self, raw: int) -> float:
        """Turn a register word into the physical value."""
        word = raw - WORD_MODULUS if self.signed and raw >= SIGN_BIT else raw
        return word * self.scale


@dataclass(frozen=True, slots=True)
class DeviceProfile:
    """Everything the library knows about one model.

    The profile describes the hardware, not the Home Assistant side: channel
    counts, the register layout, and the family-wide link properties that
    differ between families (parity codes, return-time step, address
    writability). The supported models live in ``registry.py``.
    """

    family: str
    model: str
    name: str
    layout: type[Layout]
    digital_inputs: int
    digital_outputs: int
    product_ids: tuple[int, ...] = ()
    variants: tuple[str, ...] = ()
    #: Baud rates the model supports, from the family table. Writes outside the set
    #: are refused before a frame is sent, and a code outside it reads as unknown.
    baudrates: tuple[int, ...] = tuple(BAUDRATES.values())
    parity_codes: Mapping[str, int] = field(
        default_factory=lambda: MappingProxyType(dict(DEFAULT_PARITY_CODES))
    )
    bus_delay_step_ms: int = 1
    analog_inputs: tuple[AnalogChannel, ...] = ()
    correction: CorrectionKind | None = None
    address_writable: bool = False
    bus_settings_need_power_cycle: bool = True
    has_service_block: bool = True

    def __post_init__(self) -> None:
        """Reject a profile the library cannot serve."""
        if not isinstance(self.layout, type) or not issubclass(self.layout, Layout):
            raise UnknownLayoutError(self.layout)
        if self.digital_inputs < 0 or self.digital_outputs < 0:
            message = f"{self.model}: channel counts cannot be negative"
            raise ValueError(message)
        if self.bus_delay_step_ms <= 0:
            message = f"{self.model}: return-time step must be positive"
            raise ValueError(message)
        if set(self.parity_codes) != {"N", "O", "E"}:
            message = f"{self.model}: parity codes must define N, O and E"
            raise ValueError(message)
        if not self.product_ids:
            message = f"{self.model}: at least one product ID is required"
            raise ValueError(message)
        if not self.baudrates:
            message = f"{self.model}: at least one baud rate is required"
            raise ValueError(message)
        unknown = sorted(set(self.baudrates) - set(BAUDRATES.values()))
        if unknown:
            message = f"{self.model}: baud rates outside the code table: {unknown}"
            raise ValueError(message)


def ensure_variant(profile: DeviceProfile, variant: str | None) -> str | None:
    """Return the variant to use, rejecting a missing or unknown one."""
    if not profile.variants:
        if variant is not None:
            raise UnknownVariantError(variant, profile.variants)
        return None
    if variant is None or variant not in profile.variants:
        raise UnknownVariantError(variant, profile.variants)
    return variant


__all__ = ["AnalogChannel", "DeviceProfile", "ensure_variant"]
