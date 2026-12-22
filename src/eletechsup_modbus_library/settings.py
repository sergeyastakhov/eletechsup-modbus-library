"""Public description of a numeric setting: name, address, range and step."""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import ROUND_HALF_DOWN, Decimal
from typing import Any

__all__ = ["SettingSpec"]


@dataclass(frozen=True, slots=True)
class SettingSpec:
    """One numeric setting: what it is called, where it lives and its limits.

    ``minimum``, ``maximum``, ``step`` and ``unit`` describe the value in its
    physical unit. ``raw_minimum`` and ``raw_maximum`` are the values in the
    device's register units. A caller builds a number entity or validates a
    value from this description instead of repeating the family limits.
    """

    name: str
    address: int
    minimum: float
    maximum: float
    step: float
    unit: str | None
    raw_minimum: int
    raw_maximum: int
    integer: bool

    def coerce(self, value: Any) -> float | int:
        """Return the value snapped to the step, or raise ``ValueError``.

        The value is checked before it is snapped: a number outside the stated
        range is rejected even when rounding would move it back inside. Ties
        between two steps go down, which keeps the behaviour of the old
        answer-delay setter. Nothing is sent to the bus by this method.
        """
        if isinstance(value, bool) or not isinstance(value, int | float | str):
            message = f"{self.name} takes a number, not {value!r}"
            raise ValueError(message)
        try:
            numeric = float(value)
        except (TypeError, ValueError) as err:
            message = f"{self.name} takes a number, not {value!r}"
            raise ValueError(message) from err
        if not math.isfinite(numeric):
            message = f"{self.name} takes a finite number, not {value!r}"
            raise ValueError(message)

        number = Decimal(str(numeric))
        minimum = Decimal(str(self.minimum))
        maximum = Decimal(str(self.maximum))
        if not minimum <= number <= maximum:
            raise ValueError(
                f"{self.name} must be between {self.minimum} and {self.maximum}"
                f" {self.unit or ''}".rstrip()
                + f", not {value!r}"
            )

        step = Decimal(str(self.step))
        if step <= 0:
            message = f"{self.name} has a non-positive step"
            raise ValueError(message)
        snapped = (number / step).quantize(Decimal(1), rounding=ROUND_HALF_DOWN) * step
        if not minimum <= snapped <= maximum:
            raise ValueError(
                f"{self.name} must be between {self.minimum} and {self.maximum}"
                f" {self.unit or ''}".rstrip()
                + f", not {value!r}"
            )
        return int(snapped) if self.integer else float(snapped)

    def matches(self, expected: float, stored: Any) -> bool:
        """Whether a read-back value is the expected value within half a step."""
        if stored is None:
            return False
        try:
            return abs(float(stored) - float(expected)) <= self.step / 2
        except TypeError, ValueError:
            return False
