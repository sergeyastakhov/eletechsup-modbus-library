"""Coercion of register values written to a device."""

from __future__ import annotations

from typing import Any

__all__ = ["register_word"]


def register_word(value: Any, *, minimum: int, maximum: int) -> int:
    """Coerce a register value, rejecting anything outside ``minimum..maximum``.

    The device stores whole words, so a float, a boolean or a value outside the
    documented range is a caller mistake and is rejected before a frame is built.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        message = f"expected an integer register value, got {value!r}"
        raise ValueError(message)
    if not minimum <= value <= maximum:
        message = f"value {value} is outside {minimum}..{maximum}"
        raise ValueError(message)
    return value
