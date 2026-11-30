"""Profile types: what a model is and how its values decode."""

from __future__ import annotations

from dataclasses import dataclass

from .const import SIGN_BIT, WORD_MODULUS
from .errors import UnknownVariantError
from .families import DeviceFamily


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

    The profile describes the model: its name, product IDs, channel counts, analog
    channels and hardware variants. Facts shared by the whole family — the register
    map, the link parameters, the correction kind and the service block — live in
    ``family``, so a model does not repeat them. The supported models live in
    ``registry.py``.
    """

    family: DeviceFamily
    model: str
    name: str
    digital_inputs: int
    digital_outputs: int
    product_ids: tuple[int, ...] = ()
    variants: tuple[str, ...] = ()
    analog_inputs: tuple[AnalogChannel, ...] = ()

    def __post_init__(self) -> None:
        """Reject a profile the library cannot serve."""
        _require_family(self.family, self.model)
        if self.digital_inputs < 0 or self.digital_outputs < 0:
            message = f"{self.model}: channel counts cannot be negative"
            raise ValueError(message)
        if not self.product_ids:
            message = f"{self.model}: at least one product ID is required"
            raise ValueError(message)


def _require_family(family: object, model: str) -> None:
    """Reject a profile that does not point at a family description.

    The check takes ``object`` so it also guards callers that build a profile from
    untyped data, such as a configuration file or a test double.
    """
    if not isinstance(family, DeviceFamily):
        message = f"{model!r}: family must be a DeviceFamily, got {family!r}"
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
