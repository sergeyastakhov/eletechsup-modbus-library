"""Exceptions raised by the Eletechsup Modbus library."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable


class EletechsupError(Exception):
    """Base class for every error raised by this library."""


class UnknownFamilyError(EletechsupError):
    """The requested family has no registered profiles."""

    def __init__(self, family: str) -> None:
        """Name the family that is not registered."""
        super().__init__(f"unknown family {family!r}")
        self.family = family


class UnknownModelError(EletechsupError):
    """The requested model is not registered."""

    def __init__(self, model: str) -> None:
        """Name the model that is not registered."""
        super().__init__(f"unknown model {model!r}")
        self.model = model


class UnknownLayoutError(EletechsupError):
    """A profile declares a layout that is not a ``Layout`` subclass."""

    def __init__(self, layout: object) -> None:
        """Name the rejected layout."""
        super().__init__(f"layout {layout!r} is not a Layout subclass")
        self.layout = layout


class UnknownVariantError(EletechsupError):
    """A hardware variant is missing or not declared by the profile."""

    def __init__(self, variant: str | None, variants: Iterable[str]) -> None:
        """Name the rejected variant and the declared ones."""
        declared = ", ".join(sorted(variants)) or "none"
        super().__init__(f"unknown hardware variant {variant!r} (declared: {declared})")
        self.variant = variant


class UnknownSensorTypeError(EletechsupError):
    """A sensor type is missing or not declared by the profile."""

    def __init__(
        self,
        model: str,
        sensor_type: str | None,
        sensor_types: Iterable[str],
    ) -> None:
        """Name the model, the rejected type and the declared ones."""
        declared = ", ".join(sorted(sensor_types)) or "none"
        super().__init__(f"{model}: unknown sensor type {sensor_type!r} (declared: {declared})")
        self.model = model
        self.sensor_type = sensor_type
        self.sensor_types = tuple(sorted(sensor_types))


class UnsupportedOperationError(EletechsupError):
    """The model has no register or block this operation needs."""

    def __init__(self, model: str, operation: str) -> None:
        """Name the model and the operation it cannot do."""
        super().__init__(f"{model} does not support {operation}")
        self.model = model
        self.operation = operation


class ResetUnitRequiredError(EletechsupError):
    """A factory reset needs a unit bound to a family-specific address."""

    def __init__(self, model: str, unit_id: int) -> None:
        """Name the model and the address the reset frame must target."""
        super().__init__(
            f"{model} factory reset needs a reset unit bound to address 0x{unit_id:02X}; "
            "pass it as reset_unit"
        )
        self.model = model
        self.unit_id = unit_id


class ChannelOutOfRangeError(EletechsupError):
    """A channel number does not exist on this model."""

    def __init__(self, channel: int, limit: int) -> None:
        """Name the channel and the number of available channels."""
        super().__init__(f"channel {channel} is outside 0..{limit - 1}")
        self.channel = channel
        self.limit = limit


class ValueOutOfRangeError(EletechsupError):
    """A value is outside the range the protocol accepts."""

    def __init__(self, field: str, value: int, minimum: int, maximum: int) -> None:
        """Name the field, the value and the accepted range."""
        super().__init__(f"{field} value {value} is outside {minimum}..{maximum}")
        self.field = field
        self.value = value
        self.minimum = minimum
        self.maximum = maximum


class UnsupportedValueError(EletechsupError):
    """A value is not one of the discrete values the device supports."""

    def __init__(self, field: str, value: int, supported: Iterable[int]) -> None:
        """Name the field, the rejected value and the supported values."""
        options = ", ".join(str(item) for item in sorted(supported))
        super().__init__(f"{field} value {value} is not supported; supported: {options}")
        self.field = field
        self.value = value
        self.supported = tuple(sorted(supported))


class ValueNotStoredError(EletechsupError):
    """The device acknowledged a write but kept another value."""

    def __init__(self, field: str, requested: int, stored: int | None) -> None:
        """Name the field, the requested value and what the device kept.

        ``stored`` is ``None`` when the device reports no value for the field at
        all; a read that failed is a transport error and never reaches this
        exception.
        """
        kept = "no readable value" if stored is None else str(stored)
        super().__init__(f"{field} was not stored: requested {requested}, device keeps {kept}")
        self.field = field
        self.requested = requested
        self.stored = stored
