"""Error types: attributes, messages and inheritance."""

from __future__ import annotations

import pytest

from eletechsup_modbus_library import (
    EletechsupError,
    ResetUnitRequiredError,
    UnknownFamilyError,
    UnknownModelError,
    UnknownVariantError,
    ValueNotStoredError,
)


@pytest.mark.parametrize(
    "error",
    [
        UnknownFamilyError("x"),
        UnknownModelError("10IOA99"),
        UnknownVariantError("m0", ["a", "b"]),
        ValueNotStoredError("address", 5, 1),
        ResetUnitRequiredError("R4D7G04", 0xFF),
    ],
)
def test_errors_derive_from_the_base_class(error: Exception) -> None:
    """Every library error is catchable with one base class."""
    assert isinstance(error, EletechsupError)


def test_reset_unit_error_names_the_required_address() -> None:
    """The message says which unit the reset needs, not just that it failed."""
    error = ResetUnitRequiredError("R4D7G04", 0xFF)
    assert (error.model, error.unit_id) == ("R4D7G04", 0xFF)
    assert "0xFF" in str(error)
    assert "reset_unit" in str(error)


def test_unknown_model_names_the_model() -> None:
    """The message is useful without the traceback."""
    error = UnknownModelError("10IOA99")
    assert error.model == "10IOA99"
    assert "10IOA99" in str(error)


def test_variant_error_lists_declared_variants() -> None:
    """The message tells which variants exist."""
    error = UnknownVariantError("m0", ["open", "shorted"])
    assert "open" in str(error)
    assert "shorted" in str(error)


def test_not_stored_error_keeps_both_values() -> None:
    """Both the requested and the stored value are available."""
    error = ValueNotStoredError("baudrate", 19200, 9600)
    assert (error.field, error.requested, error.stored) == ("baudrate", 19200, 9600)


def test_not_stored_error_handles_a_missing_stored_value() -> None:
    """A device that reports no value still produces a readable not-stored error."""
    error = ValueNotStoredError("baudrate code", 4, None)
    assert error.stored is None
    assert "no readable value" in str(error)
