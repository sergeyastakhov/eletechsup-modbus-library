"""Synthetic families and profiles for behaviour the built-in family does not cover."""

from __future__ import annotations

from typing import Any

from eletechsup_modbus_library import Blocks, DeviceFamily, DeviceProfile, DigitalBlock
from eletechsup_modbus_library.families.family_10ioaxx import build as build_10ioaxx
from eletechsup_modbus_library.families.family_10ioaxx.components import IOAXXState


def synthetic_family(**overrides: Any) -> DeviceFamily:
    """Build a mask-register family a test can bend.

    Every call returns a new description; a registry accepts only one description
    per family key, so tests reuse the object when they build several profiles.
    """
    base: dict[str, Any] = {
        "key": "synthetic",
        "name": "SYNTH",
        "build": build_10ioaxx,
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


def empty_blocks(unit: object, profile: DeviceProfile) -> Blocks:
    """Build no blocks at all: a family whose map is not written yet."""
    return Blocks()


def build_without_settings(unit: Any, profile: DeviceProfile) -> Blocks:
    """Build the digital block only: a family whose map has no settings block."""
    return Blocks(digital=DigitalBlock(unit, profile, IOAXXState(unit)))
