"""The renamed public API: new names exist and the old ones are gone."""

from __future__ import annotations

import importlib

import pytest

import eletechsup_modbus_library as library
from eletechsup_modbus_library import (
    AnalogInput,
    AnalogInputBlock,
    AnalogInputSpec,
    EletechsupDevice,
    PwmOutput,
    PwmOutputBlock,
    PwmOutputSpec,
    require_profile,
)


@pytest.mark.parametrize(
    ("module_name", "new_name", "old_name"),
    [
        pytest.param("blocks", "AnalogInputBlock", "AnalogBlock", id="analog-block"),
        pytest.param("blocks", "PwmOutputBlock", "PwmBlock", id="pwm-block"),
        pytest.param("channels", "AnalogInput", "AnalogChannel", id="analog-channel"),
        pytest.param("channels", "PwmOutput", "PwmChannel", id="pwm-channel"),
        pytest.param("profiles", "AnalogInputSpec", "AnalogChannelSpec", id="analog-spec"),
        pytest.param("profiles", "PwmOutputSpec", "PwmChannelSpec", id="pwm-spec"),
    ],
)
def test_public_types_use_the_new_names(module_name: str, new_name: str, old_name: str) -> None:
    """The new type is exported from its module and the root; the old one is not."""
    module = importlib.import_module(f"eletechsup_modbus_library.{module_name}")

    assert getattr(module, new_name) is getattr(library, new_name)
    assert new_name in module.__all__
    assert new_name in library.__all__
    assert not hasattr(module, old_name)
    assert not hasattr(library, old_name)
    assert old_name not in module.__all__
    assert old_name not in library.__all__
    for module_path in (f"eletechsup_modbus_library.{module_name}", "eletechsup_modbus_library"):
        with pytest.raises(ImportError):
            exec(f"from {module_path} import {old_name}", {})  # noqa: S102


def test_existing_families_expose_the_new_runtime_types(mock_modbus_unit) -> None:
    """Analog inputs and PWM outputs keep their values under the new type names."""
    analog_device = EletechsupDevice(mock_modbus_unit, require_profile("R4D7G04"))
    pwm_device = EletechsupDevice(mock_modbus_unit, require_profile("PWM8A04"))

    assert isinstance(analog_device.analog_inputs, AnalogInputBlock)
    assert isinstance(analog_device.analog_inputs.inputs[0], AnalogInput)
    assert analog_device.pwm_outputs is None
    assert isinstance(pwm_device.pwm_outputs, PwmOutputBlock)
    assert isinstance(pwm_device.pwm_outputs.outputs[0], PwmOutput)
    assert pwm_device.analog_inputs is None


def test_old_device_and_block_properties_are_gone(mock_modbus_unit) -> None:
    """Both the device and its Blocks use analog_inputs and pwm_outputs only."""
    analog_device = EletechsupDevice(mock_modbus_unit, require_profile("R4D7G04"))
    pwm_device = EletechsupDevice(mock_modbus_unit, require_profile("PWM8A04"))

    for device in (analog_device, pwm_device):
        for old_name in ("analog", "pwm"):
            assert not hasattr(device, old_name)
            assert not hasattr(device.blocks, old_name)
            with pytest.raises(AttributeError):
                getattr(device, old_name)
            with pytest.raises(AttributeError):
                getattr(device.blocks, old_name)


def test_profile_fields_use_the_new_spec_types() -> None:
    """The profile stores input and PWM specs under direction-specific names."""
    analog_profile = require_profile("R4D7G04")
    pwm_profile = require_profile("PWM8A04")

    assert isinstance(analog_profile.analog_inputs[0], AnalogInputSpec)
    assert isinstance(pwm_profile.pwm_outputs[0], PwmOutputSpec)
    assert not hasattr(pwm_profile, "pwm_channels")
    with pytest.raises(AttributeError):
        _ = pwm_profile.pwm_channels
