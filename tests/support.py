"""Synthetic families and profiles for behaviour the built-in family does not cover."""

from __future__ import annotations

from typing import Any

from eletechsup_modbus_library import DeviceFamily, DeviceProfile, MaskRegistersLayout


def synthetic_family(**overrides: Any) -> DeviceFamily:
    """Build a mask-register family a test can bend.

    Every call returns a new description; a registry accepts only one description
    per family key, so tests reuse the object when they build several profiles.
    """
    base: dict[str, Any] = {
        "key": "synthetic",
        "name": "SYNTH",
        "layout": MaskRegistersLayout,
        "min_address": 1,
        "max_address": 63,
    }
    return DeviceFamily(**{**base, **overrides})


def synthetic_profile(**overrides: Any) -> DeviceProfile:
    """Build a profile of a synthetic family, or of the one passed in."""
    base: dict[str, Any] = {
        "family": synthetic_family(),
        "model": "SYNTH01",
        "name": "SYNTH01",
        "digital_inputs": 2,
        "digital_outputs": 4,
        "product_ids": (1,),
    }
    return DeviceProfile(**{**base, **overrides})
