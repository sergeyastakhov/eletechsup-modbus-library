"""Blocks: the sub-systems a family can have.

A block owns its components, its poll and its writes. A block the family does not
have is not created at all, so a caller sees ``None`` instead of a stub that
raises. Channels of a block are the objects a caller and the integration iterate.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, ClassVar, Protocol, runtime_checkable

from modbus_connection.model import ComponentGroup

from .channels import AnalogInput, AnalogOutputChannel, DigitalInput, DigitalOutput, PwmOutput
from .const import (
    CODE_BY_BAUDRATE,
    FACTORY_RESET_VALUE,
    MAX_AUTO_REPORT_SECONDS,
    MAX_WORD,
    OUTPUT_MASK_REGISTER,
    OUTPUT_REGISTER_START,
    SETTINGS_FACTORY_RESET,
    SETTINGS_RETURN_TIME,
    Parity,
    RelationMode,
)
from .errors import (
    ChannelOutOfRangeError,
    ResetUnitRequiredError,
    UnsupportedOperationError,
    UnsupportedValueError,
    ValueNotStoredError,
    ValueOutOfRangeError,
)
from .families.base import ResetStyle
from .settings import SettingSpec
from .values import register_word

if TYPE_CHECKING:
    from collections.abc import Callable

    from modbus_connection import ModbusUnit
    from modbus_connection.model import Component, Raw

    from .commands import DOControlCommand
    from .profiles import AnalogInputSpec, AnalogOutputSpec, DeviceProfile, PwmOutputSpec

__all__ = [
    "AnalogInputBlock",
    "AnalogOutputBlock",
    "AutoReportSettingsBlock",
    "Block",
    "Blocks",
    "DigitalBlock",
    "DualAutoReportSettingsBlock",
    "PwmOutputBlock",
    "RelationSettingsBlock",
    "ServiceBlock",
    "SettingsBlock",
]

#: A model with more outputs than this keeps the high half in a second register.
MAX_SINGLE_WORD_OUTPUTS = 16

_PARITY_BY_NAME: dict[str, Parity] = {
    "N": Parity.NONE,
    "O": Parity.ODD,
    "E": Parity.EVEN,
}
_PARITY_NAME_BY_VALUE: dict[Parity, str] = {
    parity: name for name, parity in _PARITY_BY_NAME.items()
}


@runtime_checkable
class _ChannelReader(Protocol):
    """A component that exposes its channels as an indexable array of words."""

    def channel_value(self, channel: int) -> int | None: ...


@runtime_checkable
class _CorrectionReader(Protocol):
    """A component that exposes indexed correction words."""

    def correction_value(self, channel: int) -> int | None: ...


@runtime_checkable
class _ChannelWriter(Protocol):
    """A component that writes one channel of an array."""

    async def write_channel(self, channel: int, value: int) -> None: ...


def _as_int(value: object) -> int | None:
    """Return an integer register value, or ``None`` when nothing was read."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _field(component: object, name: str | None) -> int | None:
    """Read a raw component field, tolerating an absent name."""
    if component is None or name is None:
        return None
    return _as_int(getattr(component, name, None))


def _channel_word(component: Component, channel: int) -> int | None:
    """Read one raw value through a component that indexes its channels."""
    if isinstance(component, _ChannelReader):
        return _as_int(component.channel_value(channel))
    return None


class Block:
    """One sub-system: its components, its poll and its raw dump."""

    name: ClassVar[str]
    #: ``False`` for a block that is read only when the caller asks for it.
    polled: ClassVar[bool] = True

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        *components: Component,
    ) -> None:
        """Pool the components so one poll sends the fewest requests."""
        self._unit = unit
        self._profile = profile
        self._components = components
        self._group = ComponentGroup(unit, components)

    @property
    def profile(self) -> DeviceProfile:
        """The model this block belongs to."""
        return self._profile

    async def async_update(self) -> None:
        """Read every component of the block and notify their listeners."""
        await self._group.async_update()

    async def async_read_raw(self) -> Raw:
        """Read the block's registers without touching cached values.

        The registers are read straight from the unit rather than through the
        components: a dump taken for diagnostics must not replace the values the
        entities are showing and must not notify listeners.
        """
        return await self._read_components(self._components)

    async def _read_components(self, components: tuple[Component, ...]) -> Raw:
        """Read the declared ranges of ``components`` from the unit."""
        raw: Raw = {}
        for component in components:
            space = component.register_space
            reader = (
                self._unit.read_input_registers
                if space == "input"
                else self._unit.read_holding_registers
            )
            values = raw.setdefault(space, {})
            for start, end in component.register_ranges or ():
                data = await reader(start, end - start + 1)
                for offset, value in enumerate(data):
                    values[start + offset] = value
        return raw

    def notify(self) -> None:
        """Fire the update listeners of the block's components."""
        self._group.notify()


class DigitalBlock(Block):
    """Masks and coils: the digital inputs and outputs of a model."""

    name: ClassVar[str] = "digital"

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        state: Component,
    ) -> None:
        """Read the masks from ``state`` and expose one channel per bit."""
        super().__init__(unit, profile, state)
        self._state = state
        self.outputs = tuple(
            DigitalOutput(self, channel, f"output_{channel + 1}")
            for channel in range(profile.digital_outputs)
        )
        self.inputs = tuple(
            DigitalInput(self, channel, f"input_{channel + 1}")
            for channel in range(profile.digital_inputs)
        )

    @property
    def outputs_mask(self) -> int | None:
        """The output mask as last read, with the high half joined when present."""
        low = _field(self._state, "outputs")
        if low is None:
            return None
        high = _field(self._state, "outputs_hi")
        return low if high is None else low | high << 16

    @property
    def inputs_mask(self) -> int | None:
        """The input mask as last read."""
        return _field(self._state, "inputs")

    def output_bit(self, channel: int) -> bool | None:
        """Return bit ``channel`` of the output mask."""
        mask = self.outputs_mask
        return None if mask is None else bool(mask >> channel & 1)

    def input_bit(self, channel: int) -> bool | None:
        """Return bit ``channel`` of the input mask."""
        mask = self.inputs_mask
        return None if mask is None else bool(mask >> channel & 1)

    async def write_output(self, channel: int, *, on: bool) -> None:
        """Switch one output with a single coil write."""
        if not 0 <= channel < self._profile.digital_outputs:
            raise ChannelOutOfRangeError(channel, self._profile.digital_outputs)
        await self._unit.write_coil(OUTPUT_REGISTER_START + channel, on)

    async def set_outputs_mask(self, mask: int) -> None:
        """Write the whole output mask and verify it by reading the block back."""
        maximum = (1 << self._profile.digital_outputs) - 1
        if isinstance(mask, bool) or not isinstance(mask, int):
            message = f"expected an integer output mask, got {mask!r}"
            raise ValueError(message)
        if not 0 <= mask <= maximum:
            raise ValueOutOfRangeError("outputs mask", mask, 0, maximum)
        if self._profile.digital_outputs > MAX_SINGLE_WORD_OUTPUTS:
            await self._unit.write_registers(
                OUTPUT_MASK_REGISTER,
                [mask & MAX_WORD, mask >> 16 & MAX_WORD],
            )
        else:
            await self._unit.write_register(OUTPUT_MASK_REGISTER, mask)
        await self._group.async_update()
        stored = self.outputs_mask
        if stored != mask:
            raise ValueNotStoredError("outputs mask", mask, stored)

    async def send_command(
        self,
        channel: int,  # noqa: ARG002
        command: DOControlCommand,  # noqa: ARG002
        *,
        delay_seconds: int | None = None,  # noqa: ARG002
    ) -> None:
        """Refuse a channel command: this family has no command registers.

        The command enum is family-independent, so the method exists on every
        digital block and a caller can rely on it. A family whose map has command
        registers overrides it; a family whose channels are plain coils refuses
        the call before a frame instead of leaving the caller to probe for the
        method.
        """
        raise UnsupportedOperationError(self._profile.model, "digital output command")


class AnalogInputBlock(Block):
    """Measurements and their corrections: one channel pair per terminal."""

    name: ClassVar[str] = "analog_inputs"

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        measurements: Component,
        corrections: Component | None = None,
        *,
        scale: Callable[[], int | None] | None = None,
    ) -> None:
        """Keep the measurements, the corrections and the scale source.

        ``scale`` is the family's typed reader for a setting the decode depends
        on — today the PTDNC04 temperature resolution. It is a callable rather
        than a field name so the block never looks a setting up by string.
        """
        super().__init__(unit, profile, measurements)
        self._measurements = measurements
        self._corrections = corrections
        self._scale = scale
        self._correction_components: tuple[Component, ...] = (
            () if corrections is None else (corrections,)
        )
        self._correction_group = (
            None if corrections is None else ComponentGroup(unit, (corrections,))
        )
        self.inputs = tuple(
            AnalogInput(self, channel, spec) for channel, spec in enumerate(profile.analog_inputs)
        )

    async def async_update_corrections(self) -> None:
        """Read the correction coefficients of the block.

        The regular poll leaves them out: they change once in a calibration, and
        reading them every cycle would cost one frame per poll.
        """
        if self._correction_group is None:
            raise UnsupportedOperationError(self._profile.model, "analog correction")
        await self._correction_group.async_update()

    async def async_read_raw(self) -> Raw:
        """Read the block's registers, including the corrections when present."""
        raw = await super().async_read_raw()
        if self._correction_components:
            for space, values in (await self._read_components(self._correction_components)).items():
                raw.setdefault(space, {}).update(values)
        return raw

    def channel_value(self, channel: int) -> float | None:
        """Return one channel in its unit, decoded by the profile specification."""
        spec = self._profile.analog_inputs[channel]
        raw = self._measurement_word(channel, spec)
        if raw is None:
            return None
        setting = None if self._scale is None else self._scale()
        return spec.decode(raw, setting=setting)

    def correction_value(self, channel: int) -> int | None:
        """Return the correction word of one channel, if the model has one."""
        spec = self._profile.analog_inputs[channel]
        component = self._corrections or self._measurements
        if isinstance(component, _CorrectionReader):
            return _as_int(component.correction_value(channel))
        return _field(component, spec.correction_key or spec.key)

    async def write_correction(self, channel: int, value: int) -> None:
        """Write one correction and verify it when the family can."""
        if not 0 <= channel < len(self._profile.analog_inputs):
            raise ChannelOutOfRangeError(channel, len(self._profile.analog_inputs))
        if self._profile.family.correction is None:
            raise UnsupportedOperationError(self._profile.model, "analog correction")
        spec = self._profile.analog_inputs[channel]
        key = spec.correction_key or spec.key
        register_word(value, minimum=0, maximum=MAX_WORD)
        component = self._corrections or self._measurements
        if isinstance(component, _ChannelWriter):
            await component.write_channel(channel, value)
        else:
            await component.write(key, value)
        if not self._profile.family.correction_readback:
            return
        await self.async_update_corrections()
        stored = self.correction_value(channel)
        if stored != value:
            message = f"correction {key}"
            raise ValueNotStoredError(message, value, stored)

    def _measurement_word(self, channel: int, spec: AnalogInputSpec) -> int | None:
        """Read one raw measurement, whatever form the component has."""
        if isinstance(self._measurements, _ChannelReader):
            return _as_int(self._measurements.channel_value(channel))
        return _field(self._measurements, spec.key)


class AnalogOutputBlock(Block):
    """Voltage setpoints and output coefficients, without measured feedback."""

    name: ClassVar[str] = "analog_outputs"

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        outputs: Component,
        coefficients: Component,
    ) -> None:
        """Read setpoints in the regular poll and coefficients on request."""
        super().__init__(unit, profile, outputs)
        self._outputs = outputs
        self._coefficients = coefficients
        self._coefficient_group = ComponentGroup(unit, (coefficients,))
        self.outputs = tuple(
            AnalogOutputChannel(self, channel, spec)
            for channel, spec in enumerate(profile.analog_outputs)
        )

    async def async_update_coefficients(self) -> None:
        """Read both output coefficients without polling the setpoints."""
        await self._coefficient_group.async_update()

    async def async_read_raw(self) -> Raw:
        """Read setpoints and coefficients without changing cached values."""
        raw = await super().async_read_raw()
        for space, values in (await self._read_components((self._coefficients,))).items():
            raw.setdefault(space, {}).update(values)
        return raw

    def voltage_value(self, channel: int) -> float | None:
        """Return the stored setpoint of one channel in volts."""
        spec = self._profile.analog_outputs[channel]
        raw = _channel_word(self._outputs, channel)
        return None if raw is None else self._decode_voltage(raw, spec)

    def coefficient_value(self, channel: int) -> int | None:
        """Return the last read coefficient word of one channel."""
        return _channel_word(self._coefficients, channel)

    async def write_voltage(self, channel: int, volts: float) -> None:
        """Write one setpoint, then read the channel back and compare."""
        spec = self._channel_spec(channel)
        raw = self._voltage_word(volts, spec)
        if not isinstance(self._outputs, _ChannelWriter):
            raise UnsupportedOperationError(self._profile.model, "analog output voltage")
        await self._outputs.write_channel(channel, raw)
        await self._group.async_update()
        stored = _channel_word(self._outputs, channel)
        if stored != raw:
            raise ValueNotStoredError("analog output voltage", raw, stored)

    async def write_coefficient(self, channel: int, value: int) -> None:
        """Write one coefficient and confirm it without touching setpoints."""
        self._channel_spec(channel)
        if isinstance(value, bool) or not isinstance(value, int):
            message = f"expected an integer output coefficient, got {value!r}"
            raise ValueError(message)
        if not 0 <= value <= MAX_WORD:
            raise ValueOutOfRangeError("analog output coefficient", value, 0, MAX_WORD)
        if not isinstance(self._coefficients, _ChannelWriter):
            raise UnsupportedOperationError(self._profile.model, "analog output coefficient")
        await self._coefficients.write_channel(channel, value)
        await self._coefficient_group.async_update()
        stored = _channel_word(self._coefficients, channel)
        if stored != value:
            raise ValueNotStoredError("analog output coefficient", value, stored)

    def _channel_spec(self, channel: int) -> AnalogOutputSpec:
        """Return the profile output, refusing an index outside the model."""
        outputs = self._profile.analog_outputs
        if not 0 <= channel < len(outputs):
            raise ChannelOutOfRangeError(channel, len(outputs))
        return outputs[channel]

    @staticmethod
    def _decode_voltage(raw: int, spec: AnalogOutputSpec) -> float:
        """Turn a stored word into volts using the profile scale."""
        return float(Decimal(raw) * Decimal(str(spec.scale)))

    @staticmethod
    def _voltage_word(volts: float, spec: AnalogOutputSpec) -> int:
        """Validate a setpoint and turn it into the raw register word."""
        if isinstance(volts, bool) or not isinstance(volts, int | float):
            message = f"expected a finite voltage, got {volts!r}"
            raise ValueError(message)
        if not math.isfinite(volts):
            message = f"expected a finite voltage, got {volts!r}"
            raise ValueError(message)
        value = Decimal(str(volts))
        minimum = Decimal(str(spec.minimum))
        maximum = Decimal(str(spec.maximum))
        if not minimum <= value <= maximum:
            raise ValueOutOfRangeError("analog output voltage", volts, spec.minimum, spec.maximum)
        units = value / Decimal(str(spec.scale))
        if units != units.to_integral_value():
            message = (
                f"analog output voltage {volts!r} is not a multiple of "
                f"the channel scale {spec.scale} V"
            )
            raise ValueError(message)
        raw = int(units)
        if not 0 <= raw <= MAX_WORD:
            raise ValueOutOfRangeError("analog output word", raw, 0, MAX_WORD)
        return raw


class PwmOutputBlock(Block):
    """PWM setpoints: two registers per channel."""

    name: ClassVar[str] = "pwm_outputs"

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        frequencies: Component,
        duties: Component,
    ) -> None:
        """Keep both halves of a channel in one block so a poll reads both."""
        super().__init__(unit, profile, frequencies, duties)
        self._frequencies = frequencies
        self._duties = duties
        self.outputs = tuple(
            PwmOutput(self, channel, spec) for channel, spec in enumerate(profile.pwm_outputs)
        )

    def frequency_value(self, channel: int) -> int | None:
        """Return one channel frequency in hertz."""
        return _channel_word(self._frequencies, channel)

    def duty_value(self, channel: int) -> int | None:
        """Return one channel duty cycle in whole percent."""
        return _channel_word(self._duties, channel)

    async def write_frequency(self, channel: int, hertz: int) -> None:
        """Write one frequency in a single register and verify it."""
        spec = self._channel(channel)
        limits = (spec.frequency_min, spec.frequency_max)
        await self._write_setpoint(self._frequencies, channel, hertz, "pwm frequency", limits)

    async def write_duty(self, channel: int, percent: int) -> None:
        """Write one duty cycle in a single register and verify it."""
        spec = self._channel(channel)
        limits = (spec.duty_min, spec.duty_max)
        await self._write_setpoint(self._duties, channel, percent, "pwm duty", limits)

    def _channel(self, channel: int) -> PwmOutputSpec:
        """Return the profile channel, refusing an index outside the model."""
        channels = self._profile.pwm_outputs
        if not 0 <= channel < len(channels):
            raise ChannelOutOfRangeError(channel, len(channels))
        return channels[channel]

    async def _write_setpoint(
        self,
        component: Component,
        channel: int,
        value: int,
        label: str,
        limits: tuple[int, int],
    ) -> None:
        """Write one setpoint in a single register, then read the block back."""
        minimum, maximum = limits
        register_word(value, minimum=minimum, maximum=maximum)
        if not isinstance(component, _ChannelWriter):
            raise UnsupportedOperationError(self._profile.model, label)
        await component.write_channel(channel, value)
        await self._group.async_update()
        stored = _channel_word(component, channel)
        if stored != value:
            raise ValueNotStoredError(label, value, stored)


class SettingsBlock(Block):
    """The service block: address, speed, parity, delay, reset and reporting."""

    name: ClassVar[str] = "settings"

    def __init__(
        self,
        unit: ModbusUnit,
        profile: DeviceProfile,
        component: Component,
    ) -> None:
        """Keep the settings component; the family facts drive the meaning."""
        super().__init__(unit, profile, component)
        self._component = component
        self._message_spacing_ms: int | None = None

    @property
    def message_spacing_ms(self) -> int | None:
        """The inter-frame pause the device applies, when one is configured."""
        return self._message_spacing_ms

    @message_spacing_ms.setter
    def message_spacing_ms(self, milliseconds: int | None) -> None:
        self._message_spacing_ms = milliseconds

    def _word(self, field: str | None) -> int | None:
        """Return one raw register of the block, or ``None`` when it has none."""
        return _field(self._component, field)

    def _field_address(self, name: str) -> int | None:
        """Return the register address of one declared setting field."""
        field = self._component.declared_fields.get(name)
        address = getattr(field, "address", None)
        return address if isinstance(address, int) else None

    def _return_time_spec(self) -> SettingSpec:
        """Describe the answer delay using the family's step and limit."""
        family = self._profile.family
        return SettingSpec(
            name="return_time",
            address=SETTINGS_RETURN_TIME,
            minimum=0.0,
            maximum=float(family.bus_delay_step_ms * family.max_return_time_steps),
            step=float(family.bus_delay_step_ms),
            unit="ms",
            raw_minimum=0,
            raw_maximum=family.max_return_time_steps,
            integer=True,
        )

    def _setting_spec(self, name: str) -> SettingSpec | None:
        """Return the description of one numeric setting, when it exists."""
        if name == "return_time":
            if not self._profile.family.has_return_time or self._field_address(name) is None:
                return None
            return self._return_time_spec()
        address = self._field_address(name)
        if address is None:
            return None
        if name in ("auto_report", "auto_report_ai", "auto_report_di"):
            return SettingSpec(
                name=name,
                address=address,
                minimum=0.0,
                maximum=float(MAX_AUTO_REPORT_SECONDS),
                step=1.0,
                unit="s",
                raw_minimum=0,
                raw_maximum=MAX_AUTO_REPORT_SECONDS,
                integer=True,
            )
        if name == "timeout":
            return SettingSpec(
                name=name,
                address=address,
                minimum=0.0,
                maximum=float(MAX_WORD),
                step=1.0,
                unit="s",
                raw_minimum=0,
                raw_maximum=MAX_WORD,
                integer=True,
            )
        return None

    def writable_fields(self) -> tuple[SettingSpec, ...]:
        """Every numeric setting this block can write, in register order."""
        names = ("auto_report", "auto_report_ai", "auto_report_di", "return_time", "timeout")
        specs = tuple(spec for name in names if (spec := self._setting_spec(name)) is not None)
        return tuple(sorted(specs, key=lambda spec: spec.address))

    def _coerce_setting(self, name: str, value: int, label: str) -> int:
        """Validate a numeric setting and translate its error to the public one."""
        spec = self._setting_spec(name)
        if spec is None:
            raise UnsupportedOperationError(self._profile.model, label)
        try:
            expected = spec.coerce(value)
        except ValueError as err:
            raise ValueOutOfRangeError(label, value, int(spec.minimum), int(spec.maximum)) from err
        return int(expected)

    @property
    def product_id(self) -> int | None:
        """The Product ID the device reports, if the family has the register."""
        return self._word("product_id")

    @property
    def address(self) -> int | None:
        """The configured bus address."""
        return self._word("address")

    @property
    def return_time_ms(self) -> int | None:
        """The answer delay in milliseconds, converted from the family step."""
        raw = self._word("return_time")
        return None if raw is None else raw * self._profile.family.bus_delay_step_ms

    @property
    def baudrate(self) -> int | None:
        """The configured baud rate in bit/s, or ``None`` for an unknown code."""
        code = self._word("baudrate_code")
        reverse = {value: rate for rate, value in self._baudrate_codes.items()}
        rate = None if code is None else reverse.get(code)
        return rate if rate in self._profile.family.baudrates else None

    @property
    def parity(self) -> Parity | None:
        """The configured parity, or ``None`` for an unknown code."""
        code = self._word("parity_code")
        if code is None:
            return None
        name = self._parity_names.get(code)
        return _PARITY_BY_NAME.get(name) if name is not None else None

    async def set_return_time(self, milliseconds: int) -> int:
        """Set the answer delay and return the milliseconds the device keeps."""
        if not self._profile.family.has_return_time:
            raise UnsupportedOperationError(self._profile.model, "return time write")
        spec = self._setting_spec("return_time")
        if spec is None:
            raise UnsupportedOperationError(self._profile.model, "return time write")
        expected = self._coerce_setting("return_time", milliseconds, "return time")
        units = round(expected / spec.step)
        await self._write("return_time", units)
        return int(expected)

    async def set_address(self, address: int) -> int:
        """Write the bus address and return it.

        A family whose address is set by switches refuses the write before a
        frame. A family whose address applies immediately is not verified through
        the same unit: the device already answers on the new address.
        """
        family = self._profile.family
        if not family.address_writable:
            raise UnsupportedOperationError(self._profile.model, "bus address write")
        self._check_value("bus address", address, family.min_address, family.max_address)
        if family.address_applies_immediately:
            if not hasattr(self._component, "address"):
                raise UnsupportedOperationError(self._profile.model, "bus address write")
            await self._component.write("address", address)
            return address
        await self._write("address", address, label="bus_address")
        return address

    async def set_link(
        self,
        *,
        baudrate: int | None = None,
        parity: Parity | None = None,
    ) -> None:
        """Write the baud rate and the parity, then verify both codes."""
        family = self._profile.family
        if baudrate is not None and not family.baudrate_writable:
            raise UnsupportedOperationError(self._profile.model, "baudrate write")
        if baudrate is None and parity is None:
            message = "nothing to write: pass baudrate, parity or both"
            raise ValueError(message)
        baud_code = None
        if baudrate is not None:
            if baudrate not in family.baudrates:
                raise UnsupportedValueError("baudrate", baudrate, family.baudrates)
            baud_code = self._baudrate_codes.get(baudrate)
            if baud_code is None:
                raise UnsupportedValueError("baudrate", baudrate, family.baudrates)
        parity_code = self._parity_code(parity)
        if baud_code is not None:
            await self._component.write("baudrate_code", baud_code)
        if parity_code is not None:
            await self._component.write("parity_code", parity_code)
        await self.async_update()
        if baud_code is not None and self._word("baudrate_code") != baud_code:
            raise ValueNotStoredError("baudrate code", baud_code, self._word("baudrate_code"))
        if parity_code is not None and self._word("parity_code") != parity_code:
            raise ValueNotStoredError("parity code", parity_code, self._word("parity_code"))

    async def factory_reset(self, *, reset_unit: ModbusUnit | None = None) -> None:
        """Reset the device to factory defaults.

        The reset is not verified: after it the device changes speed, parity,
        address and delay, so a read-back would fail for reasons that are not an
        error. A family may document the reset frame as targeting a special unit
        id instead of the device address; such a family declares
        ``reset_unit_id`` and the caller passes a unit bound to that address.
        """
        family = self._profile.family
        if family.reset_style is ResetStyle.NONE:
            raise UnsupportedOperationError(self._profile.model, "factory reset")
        if family.reset_style is ResetStyle.SPEED_CODE:
            code = family.reset_code
            if code is None or not hasattr(self._component, "baudrate_code"):
                raise UnsupportedOperationError(self._profile.model, "factory reset")
            await self._component.write("baudrate_code", code)
            return
        if family.reset_unit_id is None:
            if not hasattr(self._component, "factory_reset"):
                raise UnsupportedOperationError(self._profile.model, "factory reset")
            await self._component.write("factory_reset", FACTORY_RESET_VALUE)
            return
        if reset_unit is None:
            raise ResetUnitRequiredError(self._profile.model, family.reset_unit_id)
        await reset_unit.write_register(SETTINGS_FACTORY_RESET, FACTORY_RESET_VALUE)

    async def _write(
        self,
        field: str,
        value: int,
        *,
        label: str | None = None,
        operation: str | None = None,
    ) -> None:
        """Write one settings field, then read the block back and compare."""
        if not hasattr(self._component, field):
            raise UnsupportedOperationError(self._profile.model, operation or field)
        await self._component.write(field, value)
        await self.async_update()
        stored = self._word(field)
        if stored != value:
            raise ValueNotStoredError(label or field, value, stored)

    @property
    def _baudrate_codes(self) -> dict[int, int]:
        """The rate-to-code map of the family, or the common table."""
        codes = self._profile.family.baudrate_codes
        return dict(codes) if codes is not None else CODE_BY_BAUDRATE

    @property
    def _parity_names(self) -> dict[int, str]:
        """Invert the family parity map: code to name."""
        return {code: name for name, code in self._profile.family.parity_codes.items()}

    def _parity_code(self, parity: Parity | None) -> int | None:
        """Return the register code for a parity, or ``None`` when not writing one."""
        if parity is None:
            return None
        if not self._profile.family.parity_codes:
            raise UnsupportedOperationError(self._profile.model, "parity write")
        if parity not in Parity._value2member_map_:
            raise ValueOutOfRangeError("parity", int(parity), 0, 2)
        code = self._profile.family.parity_codes.get(_PARITY_NAME_BY_VALUE[parity])
        if code is None:
            raise ValueOutOfRangeError("parity", int(parity), 0, 2)
        return code

    @staticmethod
    def _check_value(field: str, value: int, minimum: int, maximum: int) -> None:
        if not minimum <= value <= maximum:
            raise ValueOutOfRangeError(field, value, minimum, maximum)


class AutoReportSettingsBlock(SettingsBlock):
    """A settings block that reports its values periodically."""

    @property
    def auto_report_seconds(self) -> int | None:
        """The single auto-report period, in seconds."""
        return self._word("auto_report")

    async def set_auto_report(self, seconds: int) -> None:
        """Set the single auto-report period and verify it."""
        expected = self._coerce_setting("auto_report", seconds, "auto report")
        await self._write("auto_report", expected)


class DualAutoReportSettingsBlock(AutoReportSettingsBlock):
    """A settings block with separate analog and discrete report periods."""

    @property
    def auto_report_ai_seconds(self) -> int | None:
        """The analog auto-report period, in seconds."""
        return self._word("auto_report_ai")

    @property
    def auto_report_di_seconds(self) -> int | None:
        """The discrete auto-report period, in seconds."""
        return self._word("auto_report_di")

    async def set_auto_report_ai(self, seconds: int) -> None:
        """Set the analog auto-report period and verify it."""
        expected = self._coerce_setting("auto_report_ai", seconds, "analog auto report")
        await self._write("auto_report_ai", expected)

    async def set_auto_report_di(self, seconds: int) -> None:
        """Set the discrete auto-report period and verify it."""
        expected = self._coerce_setting("auto_report_di", seconds, "discrete auto report")
        await self._write("auto_report_di", expected)


class RelationSettingsBlock(SettingsBlock):
    """A settings block whose outputs follow its inputs in a selectable mode."""

    @property
    def relation(self) -> RelationMode | None:
        """The decoded relation mode, or ``None`` for an unknown code."""
        code = self._word("relation")
        if code is None:
            return None
        return RelationMode(code) if code in RelationMode._value2member_map_ else None

    async def set_relation(self, mode: RelationMode) -> None:
        """Set the relation between inputs and outputs and verify it."""
        if mode not in RelationMode._value2member_map_:
            raise ValueOutOfRangeError("relation", int(mode), 0, 5)
        await self._write("relation", int(mode))


class ServiceBlock(Block):
    """A documented-but-unlisted block read only for diagnostics."""

    name: ClassVar[str] = "service"
    polled: ClassVar[bool] = False

    def __init__(self, unit: ModbusUnit, profile: DeviceProfile, component: Component) -> None:
        """Keep the component; the block is never part of a normal poll."""
        super().__init__(unit, profile, component)
        self.component = component


@dataclass(frozen=True, slots=True)
class Blocks:
    """The blocks a family has; an absent one is ``None``."""

    digital: DigitalBlock | None = None
    analog_inputs: AnalogInputBlock | None = None
    pwm_outputs: PwmOutputBlock | None = None
    analog_outputs: AnalogOutputBlock | None = None
    settings: SettingsBlock | None = None
    service: ServiceBlock | None = None

    def present(self) -> tuple[Block, ...]:
        """Return the existing blocks in a stable order."""
        return tuple(
            block
            for block in (
                self.digital,
                self.analog_inputs,
                self.pwm_outputs,
                self.analog_outputs,
                self.settings,
                self.service,
            )
            if block is not None
        )
