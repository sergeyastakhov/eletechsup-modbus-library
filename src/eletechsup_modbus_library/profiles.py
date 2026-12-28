"""Profile types: what a model is and how its values decode."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .const import WORD_MODULUS, WORD_SIGN_BIT
from .families.base import DeviceFamily

#: A duty cycle is a whole percentage, so no channel may exceed this limit.
MAX_DUTY_PERCENT = 100


@dataclass(frozen=True, slots=True)
class AnalogInputSpec:
    """One measured channel: what it measures and how to decode a raw word.

    The channel is identified by its terminal, not by the quantity: two voltage
    inputs of the same range stay two channels. ``minimum`` and ``maximum`` are
    the nominal limits from the documentation; the library does not clamp a
    reading to them.
    """

    quantity: str
    unit: str
    scale: float = 1.0
    signed: bool = False
    key: str = ""
    correction_key: str | None = None
    terminal: str | None = None
    minimum: float | None = None
    maximum: float | None = None
    scale_values: tuple[tuple[int, float], ...] = ()

    def decode(self, raw: int, *, setting: int | None = None) -> float:
        """Turn a register word into the physical value.

        ``setting`` is the value of the family setting that picks the step, when
        the channel's resolution is a device setting rather than a profile
        constant; a channel without ``scale_values`` ignores it.
        """
        word = raw - WORD_MODULUS if self.signed and raw >= WORD_SIGN_BIT else raw
        scale = self.scale
        if setting is not None and self.scale_values:
            scale = dict(self.scale_values).get(setting, self.scale)
        return word * scale


@dataclass(frozen=True, slots=True)
class PwmOutputSpec:
    """One PWM output: its terminal and the limits of both setpoints.

    A PWM channel carries two numbers instead of one bit: a frequency and a duty
    cycle. ``frequency_min`` and ``frequency_max`` are the documented limits in
    hertz, ``duty_min`` and ``duty_max`` in whole percent. A zero frequency
    means the channel is held low, which is how the device is switched off.
    """

    key: str
    terminal: str
    frequency_min: int = 0
    frequency_max: int = 20_000
    duty_min: int = 0
    duty_max: int = 100


@dataclass(frozen=True, slots=True)
class AnalogOutputSpec:
    """One voltage output: its terminal, accepted bounds and channel scale.

    ``minimum`` and ``maximum`` are the accepted setpoint limits, not the
    nominal output range: the device may accept a slightly wider word range.
    ``scale`` is the physical value of one register count in volts, the same
    meaning as ``AnalogInputSpec.scale``.
    """

    key: str
    terminal: str
    minimum: float
    maximum: float
    scale: float


@dataclass(frozen=True, slots=True)
class DeviceProfile:
    """Everything the library knows about one model.

    The profile describes one version of the model: its name, product IDs, channel
    counts and the specifications of its analog and PWM channels. A documented
    measurement range is a profile of its own, so the range lives on the channels
    rather than in a table keyed by a variant. Facts shared by the whole family —
    the register map, the link parameters, the correction kind and the service
    block — live in ``family``, so a model does not repeat them. The supported
    models live in ``registry.py``.
    """

    family: DeviceFamily
    model: str
    name: str
    digital_inputs: int
    digital_outputs: int
    product_ids: tuple[int, ...] = ()
    analog_inputs: tuple[AnalogInputSpec, ...] = ()
    pwm_outputs: tuple[PwmOutputSpec, ...] = ()
    analog_outputs: tuple[AnalogOutputSpec, ...] = ()

    def __post_init__(self) -> None:
        """Reject a profile the library cannot serve."""
        _require_family(self.family, self.model)
        if self.digital_inputs < 0 or self.digital_outputs < 0:
            message = f"{self.model}: channel counts cannot be negative"
            raise ValueError(message)
        if self.family.has_product_id:
            if not self.product_ids:
                message = f"{self.model}: at least one product ID is required"
                raise ValueError(message)
        elif self.product_ids:
            message = (
                f"{self.model}: family {self.family.key!r} has no Product ID register, "
                "so the profile must not declare one"
            )
            raise ValueError(message)
        if 0 in self.product_ids:
            message = f"{self.model}: product ID 0 means the register did not answer"
            raise ValueError(message)
        _validate_analog_channels(self.analog_inputs, self.model)
        _validate_pwm_outputs(self.pwm_outputs, self.model)
        _validate_analog_outputs(self.analog_outputs, self.model)


def _require_family(family: object, model: str) -> None:
    """Reject a profile that does not point at a family description.

    The check takes ``object`` so it also guards callers that build a profile from
    untyped data, such as a configuration file or a test double.
    """
    if not isinstance(family, DeviceFamily):
        message = f"{model!r}: family must be a DeviceFamily, got {family!r}"
        raise ValueError(message)


def _validate_analog_channels(channels: tuple[AnalogInputSpec, ...], model: str) -> None:
    """Reject a profile whose analog channels cannot be told apart."""
    keys: set[str] = set()
    terminals: set[tuple[str, str]] = set()
    for channel in channels:
        if not channel.key:
            message = f"{model}: analog channel key is required"
            raise ValueError(message)
        if not channel.terminal:
            message = f"{model}: analog channel terminal is required"
            raise ValueError(message)
        if channel.key in keys:
            message = f"{model}: duplicate analog channel key {channel.key!r}"
            raise ValueError(message)
        terminal = (channel.terminal, channel.quantity)
        if terminal in terminals:
            message = f"{model}: duplicate analog channel terminal {channel.terminal!r}"
            raise ValueError(message)
        if channel.scale_values and len({code for code, _ in channel.scale_values}) != len(
            channel.scale_values
        ):
            message = f"{model}: {channel.key} declares duplicate scale values"
            raise ValueError(message)
        if (
            channel.minimum is not None
            and channel.maximum is not None
            and channel.minimum >= channel.maximum
        ):
            message = (
                f"{model}: {channel.key} limits {channel.minimum}..{channel.maximum} have no width"
            )
            raise ValueError(message)
        keys.add(channel.key)
        terminals.add(terminal)


def _validate_pwm_outputs(channels: tuple[PwmOutputSpec, ...], model: str) -> None:
    """Reject a profile whose PWM channels cannot be told apart or used."""
    keys: set[str] = set()
    terminals: set[str] = set()
    for channel in channels:
        if not channel.key:
            message = f"{model}: PWM channel key is required"
            raise ValueError(message)
        if not channel.terminal:
            message = f"{model}: PWM channel terminal is required"
            raise ValueError(message)
        if channel.key in keys:
            message = f"{model}: duplicate PWM channel key {channel.key!r}"
            raise ValueError(message)
        if channel.terminal in terminals:
            message = f"{model}: duplicate PWM channel terminal {channel.terminal!r}"
            raise ValueError(message)
        if channel.frequency_min < 0 or channel.frequency_min >= channel.frequency_max:
            message = (
                f"{model}: {channel.key} frequency limits "
                f"{channel.frequency_min}..{channel.frequency_max} have no width"
            )
            raise ValueError(message)
        if not 0 <= channel.duty_min < channel.duty_max <= MAX_DUTY_PERCENT:
            message = (
                f"{model}: {channel.key} duty limits "
                f"{channel.duty_min}..{channel.duty_max} are outside 0..100 or have no width"
            )
            raise ValueError(message)
        keys.add(channel.key)
        terminals.add(channel.terminal)


def _validate_analog_outputs(outputs: tuple[AnalogOutputSpec, ...], model: str) -> None:
    """Reject analog outputs that cannot be told apart or addressed by a value."""
    keys: set[str] = set()
    terminals: set[str] = set()
    for output in outputs:
        if not output.key:
            message = f"{model}: analog output key is required"
            raise ValueError(message)
        if not output.terminal:
            message = f"{model}: analog output terminal is required"
            raise ValueError(message)
        if output.key in keys:
            message = f"{model}: duplicate analog output key {output.key!r}"
            raise ValueError(message)
        if output.terminal in terminals:
            message = f"{model}: duplicate analog output terminal {output.terminal!r}"
            raise ValueError(message)
        if not all(
            math.isfinite(value) for value in (output.minimum, output.maximum, output.scale)
        ):
            message = f"{model}: {output.key} analog output limits must be finite"
            raise ValueError(message)
        if output.minimum >= output.maximum:
            message = (
                f"{model}: {output.key} analog output limits "
                f"{output.minimum}..{output.maximum} have no width"
            )
            raise ValueError(message)
        if output.scale <= 0:
            message = f"{model}: {output.key} analog output scale must be positive"
            raise ValueError(message)
        keys.add(output.key)
        terminals.add(output.terminal)


__all__ = ["AnalogInputSpec", "AnalogOutputSpec", "DeviceProfile", "PwmOutputSpec"]
