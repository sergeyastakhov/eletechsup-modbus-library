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
    """A profile declares a layout the library cannot read."""

    def __init__(self, layout: object) -> None:
        """Name the unsupported layout."""
        super().__init__(f"unsupported register layout {layout!r}")
        self.layout = layout


class UnknownVariantError(EletechsupError):
    """A hardware variant is missing or not declared by the profile."""

    def __init__(self, variant: str | None, variants: Iterable[str]) -> None:
        """Name the rejected variant and the declared ones."""
        declared = ", ".join(sorted(variants)) or "none"
        super().__init__(f"unknown hardware variant {variant!r} (declared: {declared})")
        self.variant = variant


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


class ValueNotStoredError(EletechsupError):
    """The device acknowledged a write but kept another value."""

    def __init__(self, field: str, requested: int, stored: int) -> None:
        """Name the field, the requested value and what the device kept."""
        super().__init__(f"{field} was not stored: requested {requested}, device keeps {stored}")
        self.field = field
        self.requested = requested
        self.stored = stored
