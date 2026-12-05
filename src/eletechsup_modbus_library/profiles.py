"""Profile types: what a model is and how its values decode."""

from __future__ import annotations

from dataclasses import dataclass

from .const import SIGN_BIT, WORD_MODULUS
from .errors import UnknownSensorTypeError, UnknownVariantError
from .families.base import DeviceFamily


@dataclass(frozen=True, slots=True)
class AnalogChannel:
    """One measured channel: what it measures and how to decode a raw word.

    The channel is identified by its terminal, not by the quantity: two voltage
    inputs of the same range stay two channels. ``maximum`` is the nominal full
    scale from the documentation; the library does not clamp a reading to it.
    """

    quantity: str
    unit: str
    scale: float = 1.0
    signed: bool = False
    key: str = ""
    correction_key: str | None = None
    terminal: str | None = None
    maximum: float | None = None
    scale_setting: str | None = None
    scale_values: tuple[tuple[int, float], ...] = ()

    def decode(self, raw: int, *, setting: int | None = None) -> float:
        """Turn a register word into the physical value.

        ``setting`` is the current value of ``scale_setting`` when the channel's
        resolution is a device setting rather than a profile constant.
        """
        word = raw - WORD_MODULUS if self.signed and raw >= SIGN_BIT else raw
        scale = self.scale
        if self.scale_setting is not None and setting is not None:
            scale = dict(self.scale_values).get(setting, self.scale)
        return word * scale


@dataclass(frozen=True, slots=True)
class DeviceProfile:
    """Everything the library knows about one model.

    The profile describes the model: its name, product IDs, channel counts, analog
    channels, hardware variants, sensor types it accepts and the nominal
    temperature range of a variant. Facts shared by the whole family — the register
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
    sensor_types: tuple[str, ...] = ()
    temperature_ranges: tuple[tuple[str, float, float], ...] = ()
    analog_inputs: tuple[AnalogChannel, ...] = ()

    def __post_init__(self) -> None:
        """Reject a profile the library cannot serve."""
        _require_family(self.family, self.model)
        if self.digital_inputs < 0 or self.digital_outputs < 0:
            message = f"{self.model}: channel counts cannot be negative"
            raise ValueError(message)
        if self.family.has_product_id:
            if not self.product_ids:
                message = f"{self.model}: at least one product ID is required"
                raise ValueError(message)
        elif self.product_ids:
            message = (
                f"{self.model}: family {self.family.key!r} has no Product ID register, "
                "so the profile must not declare one"
            )
            raise ValueError(message)
        if 0 in self.product_ids:
            message = f"{self.model}: product ID 0 means the register did not answer"
            raise ValueError(message)
        _validate_labels(self.variants, "variant", self.model)
        _validate_labels(self.sensor_types, "sensor type", self.model)
        _validate_temperature_ranges(self.temperature_ranges, self.variants, self.model)
        _validate_analog_channels(self.analog_inputs, self.model)

    def temperature_range(self, variant: str | None) -> tuple[float, float] | None:
        """Return the documented range of one variant, or ``None``.

        A variant may change only the nominal range of the measurements, so the
        range is a profile fact rather than a channel one. ``None`` means the
        profile does not say: the caller must not treat a reading as out of range
        and must not borrow another variant's range.
        """
        for label, minimum, maximum in self.temperature_ranges:
            if label == variant:
                return minimum, maximum
        return None


def _require_family(family: object, model: str) -> None:
    """Reject a profile that does not point at a family description.

    The check takes ``object`` so it also guards callers that build a profile from
    untyped data, such as a configuration file or a test double.
    """
    if not isinstance(family, DeviceFamily):
        message = f"{model!r}: family must be a DeviceFamily, got {family!r}"
        raise ValueError(message)


def _validate_labels(labels: tuple[str, ...], kind: str, model: str) -> None:
    """Reject an empty, duplicated or blank hardware label."""
    if any(not label for label in labels):
        message = f"{model}: a {kind} label must not be empty"
        raise ValueError(message)
    if len(set(labels)) != len(labels):
        message = f"{model}: duplicate {kind} label"
        raise ValueError(message)


def _validate_temperature_ranges(
    ranges: tuple[tuple[str, float, float], ...],
    variants: tuple[str, ...],
    model: str,
) -> None:
    """Reject a range that names no variant or has no width."""
    seen: set[str] = set()
    for label, minimum, maximum in ranges:
        if label not in variants:
            message = f"{model}: temperature range for undeclared variant {label!r}"
            raise ValueError(message)
        if label in seen:
            message = f"{model}: duplicate temperature range for variant {label!r}"
            raise ValueError(message)
        if minimum >= maximum:
            message = f"{model}: temperature range {minimum}..{maximum} has no width"
            raise ValueError(message)
        seen.add(label)


def _validate_analog_channels(channels: tuple[AnalogChannel, ...], model: str) -> None:
    """Reject a profile whose analog channels cannot be told apart."""
    keys: set[str] = set()
    terminals: set[tuple[str, str]] = set()
    for channel in channels:
        if not channel.key:
            message = f"{model}: analog channel key is required"
            raise ValueError(message)
        if not channel.terminal:
            message = f"{model}: analog channel terminal is required"
            raise ValueError(message)
        if channel.key in keys:
            message = f"{model}: duplicate analog channel key {channel.key!r}"
            raise ValueError(message)
        terminal = (channel.terminal, channel.quantity)
        if terminal in terminals:
            message = f"{model}: duplicate analog channel terminal {channel.terminal!r}"
            raise ValueError(message)
        if channel.scale_setting is not None and not channel.scale_values:
            message = f"{model}: {channel.key} declares a scale setting without values"
            raise ValueError(message)
        keys.add(channel.key)
        terminals.add(terminal)


def ensure_variant(profile: DeviceProfile, variant: str | None) -> str | None:
    """Return the variant to use, rejecting a missing or unknown one."""
    if not profile.variants:
        if variant is not None:
            raise UnknownVariantError(variant, profile.variants)
        return None
    if variant is None or variant not in profile.variants:
        raise UnknownVariantError(variant, profile.variants)
    return variant


def ensure_sensor_type(profile: DeviceProfile, sensor_type: str | None) -> str | None:
    """Return the sensor type to use, rejecting a missing or unknown one.

    A profile without sensor types refuses any value: the caller must not pass a
    type the model does not have, because a typo would otherwise pick a wrong
    decoding silently.
    """
    if not profile.sensor_types:
        if sensor_type is not None:
            raise UnknownSensorTypeError(profile.model, sensor_type, profile.sensor_types)
        return None
    if sensor_type is None or sensor_type not in profile.sensor_types:
        raise UnknownSensorTypeError(profile.model, sensor_type, profile.sensor_types)
    return sensor_type


__all__ = ["AnalogChannel", "DeviceProfile", "ensure_variant"]
