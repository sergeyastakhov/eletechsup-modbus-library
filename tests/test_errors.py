"""Error types: attributes, messages and inheritance."""

from __future__ import annotations

import pytest

from eletechsup_modbus_library import (
    ChannelOutOfRangeError,
    EletechsupError,
    ResetUnitRequiredError,
    UnknownFamilyError,
    UnknownModelError,
    UnsupportedOperationError,
    ValueNotStoredError,
    ValueOutOfRangeError,
)


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(UnknownFamilyError("x"), id="unknown-family"),
        pytest.param(UnknownModelError("10IOA99"), id="unknown-model"),
        pytest.param(ValueNotStoredError("address", 5, 1), id="not-stored"),
        pytest.param(ResetUnitRequiredError("R4D7G04", 0xFF), id="reset-unit"),
        pytest.param(ChannelOutOfRangeError(3, 3), id="channel-range"),
        pytest.param(ValueOutOfRangeError("pwm duty", 101, 0, 100), id="value-range"),
        pytest.param(UnsupportedOperationError("PWM8A04", "digital output"), id="unsupported"),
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


def test_channel_range_names_the_channel_and_the_limit() -> None:
    """A caller that asks for a channel the model lacks sees both numbers."""
    error = ChannelOutOfRangeError(3, 3)
    assert (error.channel, error.limit) == (3, 3)
    assert "0..2" in str(error)


def test_unsupported_operation_names_model_and_operation() -> None:
    """A block the family lacks is refused with the operation spelled out."""
    error = UnsupportedOperationError("PWM8A04", "digital output")
    assert (error.model, error.operation) == ("PWM8A04", "digital output")
    assert "pwm" in str(error).lower() or "PWM8A04" in str(error)


def test_not_stored_error_keeps_both_values() -> None:
    """Both the requested and the stored value are available."""
    error = ValueNotStoredError("baudrate", 19200, 9600)
    assert (error.field, error.requested, error.stored) == ("baudrate", 19200, 9600)


def test_not_stored_error_handles_a_missing_stored_value() -> None:
    """A device that reports no value still produces a readable not-stored error."""
    error = ValueNotStoredError("baudrate code", 4, None)
    assert error.stored is None
    assert "no readable value" in str(error)
