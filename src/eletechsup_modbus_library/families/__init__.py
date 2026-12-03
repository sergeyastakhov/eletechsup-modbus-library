"""Family packages: one subpackage per product line."""

from __future__ import annotations

from .base import DeviceFamily

__all__ = ["FAMILY_10IOAXX", "FAMILY_R4D7G04", "DeviceFamily"]


def __getattr__(name: str) -> object:
    """Load a family description on first use, avoiding an import cycle."""
    if name == "FAMILY_10IOAXX":
        from .family_10ioaxx import FAMILY_10IOAXX  # noqa: PLC0415

        return FAMILY_10IOAXX
    if name == "FAMILY_R4D7G04":
        from .family_r4d7g04 import FAMILY_R4D7G04  # noqa: PLC0415

        return FAMILY_R4D7G04
    message = f"module {__name__!r} has no attribute {name!r}"
    raise AttributeError(message)
