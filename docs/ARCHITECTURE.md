# Architecture and public API

This document describes the architecture of `eletechsup-modbus-library` 0.20.0: its data model, the
runtime object graph, the class hierarchy and the public Python API. Device facts and register maps
are separate documents; start with [`FAMILIES.md`](FAMILIES.md) or the relevant
`docs/<family>/DEVICE-FACTS.md`.

The library is a protocol library, not a Home Assistant integration. It has no dependency on Home
Assistant and never opens, closes or owns a transport connection. All I/O runs on a
`ModbusUnit` supplied by the caller; `modbus-connection` provides the transport, the declarative
register components and the request pacing.

## 1. Layers and design rules

| Layer | Public types | What it does |
|---|---|---|
| Metadata | `DeviceFamily`, `DeviceProfile`, `AnalogInputSpec`, `AnalogOutputSpec`, `PwmOutputSpec`, `SettingSpec` | Describes a family, a model and its numeric settings without touching the bus |
| Registry | `PROFILES`, `build_registry`, `families`, profile lookup functions | Finds a profile by family, model name or Product ID |
| Facade | `EletechsupDevice` | Binds one profile to one `ModbusUnit`; owns the block graph |
| Runtime blocks | `Blocks`, `Block`, `DigitalBlock`, `AnalogInputBlock`, `AnalogOutputBlock`, `PwmOutputBlock`, `SettingsBlock`, `ServiceBlock` | Read components, expose channels, perform verified writes |
| Channel views | `Channel`, `DigitalInput`, `DigitalOutput`, `AnalogInput`, `AnalogOutputChannel`, `PwmOutput` | Typed access to one value of a block |
| Register layer | `Component`, `ComponentGroup`, `Raw` from `modbus-connection` | Declarative register ranges, grouping and per-component value cache |
| Transport | `ModbusUnit` protocol from `modbus-connection` | Executes Modbus requests for one unit |

The important rules are:

- **Metadata is immutable; runtime objects are built from it.** `DeviceFamily`, `DeviceProfile`,
  `AnalogInputSpec`, `AnalogOutputSpec` and `PwmOutputSpec` are frozen dataclasses. A family's
  `build(unit, profile)` creates the mutable block objects.
- **A missing subsystem is `None`, not a stub.** `Blocks.digital`, `analog_inputs`, `pwm_outputs`,
  `analog_outputs`, `settings` and `service` are `None` when the family does not have that
  subsystem. `EletechsupDevice` exposes the same six names directly.
- **Values are last-read values.** Channels and blocks return cached values from the last successful
  read. Before a value has been read, or when the device does not report it, the result is `None`.
- **The library does not clamp.** `AnalogInputSpec.minimum` and `maximum` are nominal limits from
  the documentation; decoding returns the physical value without clipping it.
- **Reads and writes are explicit.** The caller decides when to poll and when to write. Writes are
  validated before a frame is built, and operations that promise verification read the value back
  and raise `ValueNotStoredError` on a mismatch.
- **Transport errors stay transport errors.** `ModbusTimeoutError`, `ModbusConnectionError` and
  other `ModbusError` subclasses from `modbus-connection` are not wrapped by the library. Library
  errors describe protocol and device-level failures (`EletechsupError` subclasses).

## 2. Data model

### 2.1 Static metadata

`DeviceFamily` holds everything shared by every model of a product line: the register-map builder,
link parameters, address range, answer-delay rules, correction kind and reset strategy. A
`DeviceProfile` points at one family and adds the model name, Product IDs and channel counts. The
profile is the unit the registry returns; the family is shared by all profiles of that product line.

| `DeviceFamily` field | Type | Default / meaning |
|---|---|---|
| `key` | `str` | Registry key, for example `"10ioaxx"` |
| `name` | `str` | Human-readable family name |
| `build` | `Callable[[ModbusUnit, DeviceProfile], Blocks]` | Creates the family's block graph |
| `min_address`, `max_address` | `int` | Allowed bus addresses for the family |
| `max_return_time_steps` | `int` | Family's own answer-delay limit in steps of `bus_delay_step_ms` |
| `baudrates` | `tuple[int, ...]` | Rates the family supports; defaults to every rate in the standard table |
| `baudrate_codes` | `Mapping[int, int] \| None` | Rate-to-register-code map when the family differs from the default table |
| `parity_codes` | `Mapping[str, int]` | Parity letter (`N`, `O`, `E`) to register code; empty when parity is not writable |
| `bus_delay_step_ms` | `int` | Milliseconds per answer-delay step, default `1` |
| `address_writable` | `bool` | Whether the bus address can be written, default `False` |
| `baudrate_writable` | `bool` | Whether the baud rate can be written, default `True` |
| `address_applies_immediately` | `bool` | Whether a new address is effective without a power cycle, default `False` |
| `bus_settings_need_power_cycle` | `bool` | Whether the family's bus settings need a power cycle, default `True` |
| `has_product_id` | `bool` | Whether `0x00F7` is a Product ID register, default `True` |
| `has_return_time` | `bool` | Whether the answer-delay register exists, default `True` |
| `reset_unit_id` | `int \| None` | Special unit id for the reset frame, when the family needs one |
| `reset_style` | `ResetStyle` | `FRAME`, `SPEED_CODE` or `NONE`, default `FRAME` |
| `reset_code` | `int \| None` | Code written to the speed register when `reset_style` is `SPEED_CODE` |
| `correction` | `CorrectionKind \| None` | `COEFFICIENT`, `ABSOLUTE`, `OFFSET` or no correction |
| `correction_readback` | `bool` | Whether corrections can be verified by reading them back, default `True` |
| `setpoints_volatile` | `bool` | Whether written setpoints are lost on power loss, default `False` |

`DeviceFamily` validates its own construction. In particular, `build` must be callable, parity codes
must define all three of `N`, `O`, `E` or be empty, `bus_delay_step_ms` must be positive,
`max_return_time_steps` must fit the protocol word limit, baud rates must belong to the standard
rate table, the address range must fit `1..254`, and a speed-code reset must carry a reset code.

| `DeviceProfile` field | Type | Meaning |
|---|---|---|
| `family` | `DeviceFamily` | Shared family description |
| `model` | `str` | Model name used as the registry key |
| `name` | `str` | Human-readable model description |
| `digital_inputs`, `digital_outputs` | `int` | Numbers of discrete channels; may be zero |
| `product_ids` | `tuple[int, ...]` | Product IDs reported by the model; required when the family has a Product ID |
| `analog_inputs` | `tuple[AnalogInputSpec, ...]` | Measurement channels |
| `pwm_outputs` | `tuple[PwmOutputSpec, ...]` | PWM channels |
| `analog_outputs` | `tuple[AnalogOutputSpec, ...]` | Writable voltage setpoints |

`DeviceProfile.__post_init__` rejects negative channel counts, missing Product IDs for families
that have the register, Product IDs declared for families that do not, Product ID `0`, duplicate
or missing channel keys/terminals, duplicate `scale_values`, empty limits, and analog-output
keys/terminals that are duplicated, missing, non-finite or paired with a non-positive step.

`AnalogInputSpec` describes one measured value:

| Field | Meaning |
|---|---|
| `quantity` | Physical quantity, for example `"voltage"`, `"temperature"` |
| `unit` | Display unit, for example `"V"`, `"°C"`, `"Ω"` |
| `scale` | Raw word to physical value factor |
| `signed` | Interpret the raw word as two's-complement `int16` |
| `key` | Channel key, used for the raw component field |
| `correction_key` | Optional raw correction field when it differs from the channel key |
| `terminal` | Terminal label from the documentation |
| `minimum`, `maximum` | Nominal limits, metadata only; readings are not clamped |
| `scale_values` | Optional `(setting_value, scale)` table when the resolution is a device setting |

`AnalogInputSpec.decode(raw, *, setting=None)` applies the optional setting-dependent scale,
subtracts the signed-word modulus when `signed` is set, and returns `word * scale`. It does not
validate against `minimum` or `maximum`.

`PwmOutputSpec` describes one PWM output: `key`, `terminal`, `frequency_min`, `frequency_max`
(default `0..20_000` Hz), `duty_min` and `duty_max` (default `0..100` percent).

`AnalogOutputSpec` describes one voltage output: `key`, `terminal`, `minimum`, `maximum` and
`scale`. The bounds are the accepted setpoint range, not a measured-output range. The profile
validation rejects duplicate keys or terminals, empty/non-finite boundaries and a non-positive
scale. The N4DAC02 profile declares `0.05..5.40 V` and `0.10..10.25 V` with a `0.01 V` scale.

`SettingSpec` describes one writable numeric setting: `name`, `address`, the physical
`minimum`/`maximum`, `step` and `unit`, the register `raw_minimum`/`raw_maximum`, and an `integer`
flag. `coerce(value)` rejects a non-number, a non-finite value or a value outside the physical
range before snapping it to the step; ties go down, matching the old answer-delay rounding. It
returns an `int` when `integer` is true and a `float` otherwise. `matches(expected, stored)` accepts a
read-back value within half a step of the expected one.

The settings that have a `SettingSpec` in 0.20.0 are the auto-report periods (`auto_report`,
`auto_report_ai`, `auto_report_di`), the answer delay (`return_time`) and the PTDNC04 restart timeout
(`timeout`). Mode enums, link registers and channel corrections stay with their typed operations.

### 2.2 Runtime object graph

`EletechsupDevice` is the public facade. Its constructor is:

```python
EletechsupDevice(
    unit: ModbusUnit,
    profile: DeviceProfile,
    *,
    message_spacing_ms: int | None = None,
)
```

It stores `modbus_unit` and `profile`, calls `profile.family.build(unit, profile)` and exposes the
resulting `blocks` container, with the six block attributes copied directly onto the device. The
optional `message_spacing_ms` is a transport setting, not a device register: it must be an integer in
`0..60000`, sets `unit.set_message_spacing(seconds)` and mirrors the value on
`SettingsBlock.message_spacing_ms` when a settings block exists.

`Blocks` is a frozen container of optional block instances. `Blocks.present()` returns them in a
fixed order: `digital`, `analog_inputs`, `pwm_outputs`, `analog_outputs`, `settings`, `service`.
`Block` is the common base for the six block classes; it holds the `ModbusUnit`, the `DeviceProfile`,
the block's `Component` objects and a `ComponentGroup` that pools their register ranges into the
fewest requests. Its public operations are `async_update()`, `async_read_raw()`, `notify()` and
the `profile` property.

The register and cache layer belongs to `modbus-connection`: a family package defines `Component`
subclasses in `families/family_<key>/components.py`; a `Block` constructs those components in its
`__init__` and owns a `ComponentGroup` over them. Components hold the cached register values.
`Block.async_update()` refreshes the group, `Block.async_read_raw()` reads the declared ranges
straight from the unit without changing that cache, and `Block.notify()` fires the component's
update listeners.

`ServiceBlock` is special: its `polled` class attribute is `False`, so `EletechsupDevice.async_update()`
skips it, but `EletechsupDevice.async_read_raw()` still includes it. The N4VIA02 family is the
current user of a service block.

The family `build` function chooses block classes and components. The resulting composition in
0.20.0 is:

| Family key | Family | Block composition |
|---|---|---|
| `10ioaxx` | 10IOAXX | `DigitalBlock`, `IOAXXSettingsBlock` |
| `25io` | 25IO | `DualCommandSetDigitalBlock`, `IO25SettingsBlock` |
| `n43vd04` | N43VD04 | `AnalogInputBlock`, `SettingsBlock` |
| `n4aia` | N4AIA | `AnalogInputBlock`, `AutoReportSettingsBlock` |
| `n4dac02` | N4DAC02 | `AnalogOutputBlock`, `SettingsBlock` |
| `n4via02` | N4VIA02 | `AnalogInputBlock`, `AutoReportSettingsBlock`, `ServiceBlock` |
| `pt21a01` | PT21A01 / PT22B01 | `AnalogInputBlock`, `PT21A01SettingsBlock` |
| `pta9b01` | PTA9B01 | `AnalogInputBlock`, `AutoReportSettingsBlock` |
| `pta9b01_clone` | PTA9B01 clone | `AnalogInputBlock`, `AutoReportSettingsBlock` |
| `ptdnc04` | PTDNC04 | `AnalogInputBlock`, `PTDNC04SettingsBlock` |
| `pwm8a04` | PWM8A04 | `PwmOutputBlock`, `SettingsBlock` |
| `r4d7g04` | R4D7G04 | `DigitalBlock`, `AnalogInputBlock`, `R4D7G04SettingsBlock` |
| `ryr` | RYR | `RyrDigitalBlock`, `SettingsBlock` |

The same families and their profile models are available at runtime through `families()` and
`profiles_for_family()`. In 0.20.0:

| Family key | Models |
|---|---|
| `10ioaxx` | `10IOA01`, `10IOA02`, `10IOA04`, `10IOA08`, `10IOA12` |
| `25io` | `25IOA08`, `25IOB16`, `25IOC32` |
| `n43vd04` | `N43VD04 5 V`, `N43VD04 10 V`, `N43VD04 20 V` |
| `n4aia` | `N4AIA08`, `N4AIB16`, `N4AIC24` |
| `n4dac02` | `N4DAC02` |
| `n4via02` | `N4VIA02 1 A`, `N4VIA02 2 A`, `N4VIA02 5 A` |
| `pt21a01` | `PT21A01 A`, `PT21A01 B`, `PT22B01 A`, `PT22B01 B` |
| `pta9b01` | `PTA9B01 A`, `PTA9B01 B` |
| `pta9b01_clone` | `PTA9B01 clone` |
| `ptdnc04` | `PTDNC04 A`, `PTDNC04 B` |
| `pwm8a04` | `PWM8A04` |
| `r4d7g04` | `R4D7G04` |
| `ryr` | `RYR404A`, `RYR408B`, `RYR416C`, `RYR432D` |

`PROFILES` is the built-in immutable `Mapping[str, DeviceProfile]` keyed by the model name. Numeric
Product IDs are only unique within one family: `2508` and `2516` are used by both N4AIA and 25IO,
which is why `profile_for_product_id` takes the family key.

### 2.3 Enumerations

| Enum | Values |
|---|---|
| `Parity` | `NONE = 0`, `ODD = 1`, `EVEN = 2` |
| `RelationMode` | `UNRELATED = 0`, `SELF_LOCKING = 1`, `INTERLOCKING = 2`, `MOMENTARY = 3`, `INTERLOCKING_PAIR = 4`, `OUTPUT_FOLLOWS_INPUT = 5` |
| `CorrectionKind` | `COEFFICIENT`, `ABSOLUTE`, `OFFSET` |
| `ResetStyle` | `FRAME`, `SPEED_CODE`, `NONE` |
| `DOControlCommand` | `ON`, `OFF`, `TOGGLE`, `INTERLOCK`, `MOMENTARY`, `DELAY`, `ALL_ON`, `ALL_OFF` |
| `TemperatureUnit` | `CELSIUS = 0`, `FAHRENHEIT = 1` |
| `TemperatureResolution` | `TENTH = 0`, `HUNDREDTH = 1` |

`CommandSet` is a family-25IO enum: `DEFAULT = "default"`, `M0_SHORTED = "m0_shorted"`.

## 3. Class diagrams

### 3.1 Static metadata

```mermaid
classDiagram
    class DeviceFamily {
        +key
        +name
        +build
        +min_address
        +max_address
        +baudrates
        +parity_codes
        +bus_delay_step_ms
        +max_return_time_steps
        +address_writable
        +baudrate_writable
        +address_applies_immediately
        +bus_settings_need_power_cycle
        +has_product_id
        +has_return_time
        +reset_style
        +reset_code
        +reset_unit_id
        +correction
        +correction_readback
        +setpoints_volatile
    }

    class DeviceProfile {
        +family
        +model
        +name
        +digital_inputs
        +digital_outputs
        +product_ids
        +analog_inputs
        +pwm_outputs
        +analog_outputs
    }

    class AnalogInputSpec {
        +quantity
        +unit
        +scale
        +signed
        +key
        +correction_key
        +terminal
        +minimum
        +maximum
        +scale_values
        +decode(raw, setting)
    }

    class AnalogOutputSpec {
        +key
        +terminal
        +minimum
        +maximum
        +scale
    }

    class PwmOutputSpec {
        +key
        +terminal
        +frequency_min
        +frequency_max
        +duty_min
        +duty_max
    }

    class SettingSpec {
        +name
        +address
        +minimum
        +maximum
        +step
        +unit
        +raw_minimum
        +raw_maximum
        +integer
        +coerce(value)
        +matches(expected, stored)
    }

    DeviceProfile "*" --> "1" DeviceFamily : uses
    DeviceProfile "1" o-- "0..*" AnalogInputSpec : analog_inputs
    DeviceProfile "1" o-- "0..*" PwmOutputSpec : pwm_outputs
    DeviceProfile "1" o-- "0..*" AnalogOutputSpec : analog_outputs
```

### 3.2 Runtime object graph and core class hierarchy

```mermaid
classDiagram
    class ModbusUnit {
        <<external>>
    }
    class Component {
        <<external>>
    }
    class ComponentGroup {
        <<external>>
    }

    class EletechsupDevice {
        +modbus_unit
        +profile
        +blocks
        +digital
        +analog_inputs
        +pwm_outputs
        +analog_outputs
        +settings
        +service
        +message_spacing_ms
        +async_update()
        +async_read_raw()
        +set_message_spacing()
    }

    class Blocks {
        +digital
        +analog_inputs
        +pwm_outputs
        +analog_outputs
        +settings
        +service
        +present()
    }

    class Block {
        +profile
        +async_update()
        +async_read_raw()
        +notify()
    }

    class DigitalBlock {
        +outputs
        +inputs
        +outputs_mask
        +inputs_mask
        +write_output()
        +set_outputs_mask()
        +send_command()
    }
    class AnalogInputBlock {
        +inputs
        +async_update_corrections()
        +channel_value()
        +correction_value()
        +write_correction()
    }
    class PwmOutputBlock {
        +outputs
        +frequency_value()
        +duty_value()
        +write_frequency()
        +write_duty()
    }
    class AnalogOutputBlock {
        +outputs
        +async_update_coefficients()
        +voltage_value()
        +coefficient_value()
        +write_voltage()
        +write_coefficient()
    }
    class SettingsBlock {
        +product_id
        +address
        +return_time_ms
        +baudrate
        +parity
        +message_spacing_ms
        +writable_fields()
        +set_return_time()
        +set_address()
        +set_link()
        +factory_reset()
    }
    class ServiceBlock {
        +component
    }

    class Channel {
        +index
        +key
        +terminal
    }
    class DigitalOutput {
        +value
        +set()
    }
    class DigitalInput {
        +value
    }
    class AnalogInput {
        +value
        +correction
        +set_correction()
    }
    class PwmOutput {
        +frequency
        +duty
        +set_frequency()
        +set_duty()
    }
    class AnalogOutputChannel {
        +value
        +coefficient
        +set_voltage()
        +set_coefficient()
    }

    class DeviceProfile
    class AnalogInputSpec
    class AnalogOutputSpec
    class PwmOutputSpec
    class SettingSpec

    EletechsupDevice "1" *-- "1" Blocks
    EletechsupDevice --> "1" DeviceProfile
    EletechsupDevice --> "1" ModbusUnit
    Blocks "1" o-- "0..*" Block
    Block <|-- DigitalBlock
    Block <|-- AnalogInputBlock
    Block <|-- AnalogOutputBlock
    Block <|-- PwmOutputBlock
    Block <|-- SettingsBlock
    Block <|-- ServiceBlock
    DigitalBlock "1" o-- "0..*" DigitalOutput
    DigitalBlock "1" o-- "0..*" DigitalInput
    AnalogInputBlock "1" o-- "0..*" AnalogInput
    AnalogOutputBlock "1" o-- "0..*" AnalogOutputChannel
    PwmOutputBlock "1" o-- "0..*" PwmOutput
    Channel <|-- DigitalOutput
    Channel <|-- DigitalInput
    Channel <|-- AnalogInput
    Channel <|-- AnalogOutputChannel
    Channel <|-- PwmOutput
    DigitalOutput --> "1" DigitalBlock : delegates
    DigitalInput --> "1" DigitalBlock : delegates
    AnalogInput --> "1" AnalogInputBlock : delegates
    AnalogOutputChannel --> "1" AnalogOutputBlock : delegates
    PwmOutput --> "1" PwmOutputBlock : delegates
    AnalogInput ..> AnalogInputSpec
    AnalogOutputChannel ..> AnalogOutputSpec
    PwmOutput ..> PwmOutputSpec
    SettingsBlock ..> SettingSpec : writable_fields()
    Block "1" o-- "0..*" Component : pools
    Block --> "1" ComponentGroup : groups
    Component --> "1" ModbusUnit : reads
    ComponentGroup --> "1" ModbusUnit : groups
```

`Block` also owns a private component tuple and a `ComponentGroup`; the diagram shows the
components as an aggregate so it does not imply that components are public objects.

### 3.3 Family-specific specializations

The core hierarchy above is always present. Families that need different wire behaviour or
additional typed settings subclass one of the core blocks; the table is the complete set of
specializations in 0.20.0.

| Class | Base class(es) | Family | Additional public API |
|---|---|---|---|
| `RyrDigitalBlock` | `DigitalBlock` | `ryr` | `send_command()` using command registers; import from `families.family_ryr.blocks` |
| `DualCommandSetDigitalBlock` | `DigitalBlock` | `25io` | `command_set`, `async_detect_command_set()`, command/coil implementations of `write_output`, `set_outputs_mask` and `send_command` |
| `IO25SettingsBlock` | `RelationSettingsBlock`, `AutoReportSettingsBlock` | `25io` | Relation and auto-report settings inherited |
| `IOAXXSettingsBlock` | `RelationSettingsBlock`, `AutoReportSettingsBlock` | `10ioaxx` | `firmware`, `return_time_step_ms`, `max_return_time_steps`, `max_return_time_ms`, `async_detect_firmware()` |
| `R4D7G04SettingsBlock` | `RelationSettingsBlock`, `DualAutoReportSettingsBlock` | `r4d7g04` | Relation and both auto-report periods |
| `PT21A01SettingsBlock` | `AutoReportSettingsBlock` | `pt21a01` | `temperature_unit`, `set_temperature_unit()` |
| `PTDNC04SettingsBlock` | `AutoReportSettingsBlock` | `ptdnc04` | `resolution`, `set_resolution()`, `timeout`, `set_timeout()` |

`IOAXXSettingsBlock` is exported from the `family_10ioaxx` package; `DualCommandSetDigitalBlock`,
`IO25SettingsBlock` and `CommandSet` from `family_25io`; `R4D7G04SettingsBlock` from
`family_r4d7g04`; `PT21A01SettingsBlock` and `TemperatureUnit` from `family_pt21a01`;
`PTDNC04SettingsBlock` and `TemperatureResolution` from `family_ptdnc04`. `RyrDigitalBlock` is in
the `family_ryr.blocks` module. The remaining families use the base blocks directly.

## 4. Public API

All classes and functions listed below are available from the package root unless a family module
path is given explicitly.

### 4.1 Constructing a device

```python
from eletechsup_modbus_library import EletechsupDevice, require_profile

profile = require_profile("10IOA04")
device = EletechsupDevice(unit, profile, message_spacing_ms=100)

await device.async_update()
if device.digital is not None:
    print(device.digital.outputs[0].value)
```

`unit` comes from `modbus_connection` (or an object implementing its `ModbusUnit` protocol). The
library does not create, open or close it. The same `ModbusUnit` may serve several calls and blocks;
the transport's pacer serialises requests on the wire.

### 4.2 `EletechsupDevice`

| Member | Description |
|---|---|
| `modbus_unit` | The unit passed to the constructor |
| `profile` | The `DeviceProfile` passed to the constructor |
| `blocks` | The `Blocks` container returned by the family builder |
| `digital`, `analog_inputs`, `pwm_outputs`, `analog_outputs`, `settings`, `service` | Direct references to the corresponding blocks, or `None` |
| `message_spacing_ms` | The configured pause in milliseconds, or `None` when not configured |
| `set_message_spacing(milliseconds)` | Set `0..60000` ms; forwards seconds to the unit and mirrors the value on the settings block; invalid values raise `ValueError` |
| `async_update(*blocks)` | Poll the selected blocks, or every present polled block when no argument is given. A `ModbusError` in one block does not stop the others; the first error is re-raised after all blocks have been attempted. Blocks with `polled = False` are skipped |
| `async_read_raw(*blocks)` | Read the declared register ranges of the selected blocks, or every present block including the service block, without updating cached values or firing listeners. Transport errors propagate |

`async_update()` and `async_read_raw()` are `async`; no method of the library creates background
tasks or owns an event loop.

### 4.3 Blocks

| Class | Key public members |
|---|---|
| `Block` | `profile`; `async_update()`, `async_read_raw()`, `notify()`; class variables `name` and `polled` |
| `Blocks` | Fields `digital`, `analog_inputs`, `pwm_outputs`, `analog_outputs`, `settings`, `service`; `present()` returns the non-`None` blocks in that order |
| `DigitalBlock` | `outputs`, `inputs`; `outputs_mask`, `inputs_mask`; `output_bit(channel)`, `input_bit(channel)`; `write_output(channel, *, on)`, `set_outputs_mask(mask)`, `send_command(channel, command, *, delay_seconds=None)` |
| `AnalogInputBlock` | `inputs`; `async_update_corrections()`; `channel_value(channel)`, `correction_value(channel)`, `write_correction(channel, value)` |
| `AnalogOutputBlock` | `outputs`; `async_update_coefficients()`; `voltage_value(channel)`, `coefficient_value(channel)`, `write_voltage(channel, volts)`, `write_coefficient(channel, value)` |
| `PwmOutputBlock` | `outputs`; `frequency_value(channel)`, `duty_value(channel)`, `write_frequency(channel, hertz)`, `write_duty(channel, percent)` |
| `SettingsBlock` | `product_id`, `address`, `return_time_ms`, `baudrate`, `parity`, `message_spacing_ms`; `writable_fields()`, `set_return_time(milliseconds)`, `set_address(address)`, `set_link(*, baudrate=None, parity=None)`, `factory_reset(*, reset_unit=None)` |
| `ServiceBlock` | `component`; not part of the normal poll (`polled = False`), included in raw dumps |

Detailed behaviour:

- **`DigitalBlock`** holds one `DigitalOutput` per profile output and one `DigitalInput` per profile
  input. `write_output()` writes a single coil. `set_outputs_mask()` validates the mask against the
  profile output count, writes one register for up to 16 outputs or two registers for more, then
  reads the group back and raises `ValueNotStoredError` on a mismatch. The base `send_command()`
  raises `UnsupportedOperationError`; RYR and 25IO override it.
- **`AnalogInputBlock`** holds one `AnalogInput` per `AnalogInputSpec`. Normal polling reads the
  measurements only; corrections are read by `async_update_corrections()`. `write_correction()`
  validates the channel and the 16-bit value, writes through a correction component or a channel
  component, and verifies the value when the family reports `correction_readback = True`. The raw
  dump includes the correction registers when the family has them.
- **`AnalogOutputBlock`** holds one `AnalogOutputChannel` per `AnalogOutputSpec`. Normal polling
  reads only the setpoint window; `async_update_coefficients()` reads the output multipliers on
  demand. `write_voltage()` checks the channel, profile bounds and step before one `FC06`, then
  reads back the same register window and raises `ValueNotStoredError` on a mismatch.
  `write_coefficient()` accepts `0..65535`, writes one register and verifies it without changing
  the setpoint cache. `.value` is the stored setpoint in volts, never a measured output; `.coefficient`
  is a separate raw word. A raw dump includes both windows without changing cached values.
- **`PwmOutputBlock`** holds one `PwmOutput` per `PwmOutputSpec`. Each of frequency and duty is written
  as one register, then verified by reading the block back. A frequency of zero is the family's
  way to hold a channel low.
- **`SettingsBlock`** reads settings from a single component and returns `None` for a field the
  family does not report. `set_return_time()` converts milliseconds by the family's
  `bus_delay_step_ms` and `max_return_time_steps`; `set_link()` validates the rate against the
  family's `baudrates` and the parity codes against the family's map; `set_address()` behaves
  according to `address_writable` and `address_applies_immediately`. `factory_reset()` follows
  `ResetStyle`: a frame, a speed-code write, or an unsupported operation.
- **`AutoReportSettingsBlock`** adds `auto_report_seconds` and `set_auto_report(seconds)`.
  **`DualAutoReportSettingsBlock`** adds `auto_report_ai_seconds`, `auto_report_di_seconds`,
  `set_auto_report_ai(seconds)` and `set_auto_report_di(seconds)`.
  **`RelationSettingsBlock`** adds `relation` and `set_relation(mode)`.
- **`IOAXXSettingsBlock`** adds `firmware` (`"fast"`, `"slow"` or `None`), its delay step and limit
  properties, and `async_detect_firmware()`. Detection reads the current delay register, uses
  `26` as a probe, restores the original value and verifies it by reading it back; see
  [`docs/10ioaxx/DEVICE-FACTS.md`](10ioaxx/DEVICE-FACTS.md).
- **`RyrDigitalBlock`** maps `DOControlCommand` to the command-register codes and writes the chosen
  channel's command register. `ALL_ON` and `ALL_OFF` are written to the channel the caller passes,
  although the device affects every output.
- **`DualCommandSetDigitalBlock`** probes `FC01` once, caches and exposes the result as
  `command_set` (`"default"`, `"m0_shorted"` or `None`), and switches the state component and
  group between command-register masks and coils. `async_detect_command_set()` forces a new probe;
  timeout and other transport errors are not turned into a guessed set.

### 4.4 Setting descriptions

`SettingsBlock.writable_fields()` returns a tuple of `SettingSpec` objects in register order. It
includes `return_time` when the family has the register, the auto-report field(s) when the component
declares them, and `timeout` when it is declared; a family block therefore lists only the settings
its component actually has. `IOAXXSettingsBlock` rebuilds the `return_time` description from the
detected firmware, so its step is 1 ms (fast) or 40 ms (slow) and its raw maximum is 1000 or 25
accordingly. The physical maximum stays 1000 ms in both cases.

The numeric setters use the same descriptions before a frame is sent. A `ValueOutOfRangeError`
carries the setter's field name and the physical minimum/maximum; a read-back mismatch remains a
`ValueNotStoredError`.

### 4.5 Channels

| Class | Properties and methods |
|---|---|
| `Channel` | `index`, `key`, `terminal`; readable `repr` by key |
| `DigitalOutput` | `value` (last known state, `bool \| None`), `set(on)` (one coil/command write through the block) |
| `DigitalInput` | `value` (`bool \| None`) |
| `AnalogInput` | `value` in the profile unit, `correction` raw correction word, `set_correction(value)` |
| `AnalogOutputChannel` | `value` in volts (a stored setpoint), `coefficient` raw word, `set_voltage(volts)`, `set_coefficient(value)` |
| `PwmOutput` | `frequency` in hertz, `duty` in percent, `set_frequency(hertz)`, `set_duty(percent)` |

Channels are views over the block: reads return the last cached value; writes delegate to the
block's validated and verified operation. A channel for a write-only correction still exposes
`correction` as `None` unless the family can read it back.

### 4.6 Profiles and registry

| Function | Returns | Raises / notes |
|---|---|---|
| `build_registry(profiles)` | Immutable `Mapping[str, DeviceProfile]` | `ValueError` for a duplicate model name or two family descriptions with one key |
| `families(registry=PROFILES)` | Sorted tuple of family keys | — |
| `family_for(key, registry=PROFILES)` | `DeviceFamily` | `UnknownFamilyError` |
| `profiles_for_family(family, registry=PROFILES)` | Tuple of profiles in registration order | `UnknownFamilyError` |
| `profile_for_model(model, registry=PROFILES)` | `DeviceProfile \| None` | Looks up by model name only |
| `profile_for_model_in_family(family, model, registry=PROFILES)` | `DeviceProfile \| None` | Also requires the family key to match |
| `profile_for_product_id(family, value, registry=PROFILES)` | `DeviceProfile \| None` | Product IDs are unique only inside one family |
| `require_profile(model, registry=PROFILES)` | `DeviceProfile` | `UnknownModelError` |

The built-in `PROFILES` mapping is created from all family `PROFILES` tuples by `build_registry`.
`DeviceProfile` validation runs when a profile is created, so a malformed profile cannot enter the
registry. `family_for()` and `profiles_for_family()` use the profile family; `family_for()` does not
require a model and is safe to call before reading a device.

`register_word(value, *, minimum, maximum)` is the low-level coercion helper: it accepts only an
`int` (not `bool`) in the inclusive range and returns it; incorrect type or range raises
`ValueError`.

### 4.7 Enumerations and commands

`DOControlCommand` is family-independent: `ON`, `OFF`, `TOGGLE`, `INTERLOCK`, `MOMENTARY`, `DELAY`,
`ALL_ON`, `ALL_OFF`. A command is always passed to a block's `send_command()`; the block maps the
name to its family's wire code, and only RYR and the 25IO command set implement the method.
`DELAY` requires `delay_seconds` in `0..255`; passing a delay with another command, or omitting it
with `DELAY`, is rejected before a frame.

`Parity`, `RelationMode`, `CorrectionKind` and `ResetStyle` describe the protocol vocabulary.
`TemperatureUnit` and `TemperatureResolution` are parsed by the PT21A01 and PTDNC04 settings blocks
respectively.

### 4.8 Errors

`EletechsupError` is the base class for library errors. Transport exceptions from
`modbus-connection` derive from `ModbusError` and are separate.

| Error | Attributes | When |
|---|---|---|
| `UnknownFamilyError` | `family` | Registry lookup by an unknown family key |
| `UnknownModelError` | `model` | `require_profile()` for an unknown model |
| `UnsupportedOperationError` | `model`, `operation` | A family has no register/operation, or a block does not support the call |
| `ResetUnitRequiredError` | `model`, `unit_id` | A reset frame needs a unit at the family's special reset address |
| `ChannelOutOfRangeError` | `channel`, `limit` | A channel index is outside the model's channel count |
| `ValueOutOfRangeError` | `field`, `value`, `minimum`, `maximum` | A typed setting value is outside its family/profile range |
| `UnsupportedValueError` | `field`, `value`, `supported` | A value is not one of a discrete set, for example a baud rate outside the family's set |
| `ValueNotStoredError` | `field`, `requested`, `stored` | A verified write read back another value, or stored `None`/no readable value |

`ValueError` is used for malformed Python-level input: wrong types, a register word outside its
16-bit range, an invalid mask type, an invalid delay, a family builder that is not callable, or a
profile that fails validation. `ValueOutOfRangeError` is used by typed setting methods where the
documented range is the contract.

### 4.9 Constants and version

`MANUFACTURER` is `"Eletechsup"`; `__version__` is the package version (`0.20.0` in this document).

Common protocol constants exported from the package root:

| Constant | Value |
|---|---|
| `OUTPUT_MASK_REGISTER` | `0x0080` |
| `INPUT_MASK_REGISTER` | `0x0090` |
| `OUTPUT_REGISTER_START` | `0x0000` |
| `SETTINGS_PRODUCT_ID` | `0x00F7` |
| `SETTINGS_FACTORY_RESET` | `0x00FB` |
| `SETTINGS_RETURN_TIME` | `0x00FC` |
| `SETTINGS_ADDRESS` | `0x00FD` |
| `SETTINGS_BAUDRATE` | `0x00FE` |
| `SETTINGS_PARITY` | `0x00FF` |
| `MAX_MODBUS_ADDRESS` | `254` |
| `MAX_UNIT_ID` | `0xFF` |
| `MAX_AUTO_REPORT_SECONDS` | `255` |
| `MAX_MESSAGE_SPACING_MS` | `60_000` |
| `MAX_RETURN_TIME_STEPS_LIMIT` | `0xFFFF` |
| `BAUDRATE_BY_CODE` | Mapping of codes `0..7` to `1200..115200` |
| `CODE_BY_BAUDRATE` | Inverse mapping |
| `DEFAULT_PARITY_CODES` | `{"N": 0, "O": 1, "E": 2}` |
| `FAMILY_*` | One `DeviceFamily` constant per family package |
| `PROFILES` | Immutable model-name-to-profile registry |

Family register windows, auto-report registers and other family-specific addresses live in each
`families/family_<key>/const.py` and in the device documentation.

## 5. Behaviour contracts

### 5.1 Polling and caching

`EletechsupDevice.async_update()` calls each selected block's `async_update()` in the order
digital, analog inputs, PWM outputs, analog outputs, settings, service. `Block.async_update()`
updates its `ComponentGroup`, so a block's declared register ranges are grouped into as few
requests as the layouts allow. The
components keep the cached values that channels and block properties read. A failed block does not
prevent the following blocks from being attempted; the first `ModbusError` is raised after the
loop. `async_read_raw()` is a separate diagnostic path: it reads the raw ranges without replacing
the cache and without notifying listeners.

### 5.2 Writes

Writes are explicit synchronous-to-the-caller coroutines: validate the argument, build and send the
frame, then optionally read back and verify it. The main verified paths are `set_outputs_mask()`,
PWM frequency/duty, analog output voltage/coefficient, correction writes with `correction_readback`,
and settings writes.
`send_command()` and `factory_reset()` intentionally do not read back (commands change output later
or globally; a reset changes the link). A family flag can make a setting unavailable; the library
then raises `UnsupportedOperationError` before a frame.

Numeric settings (`auto_report`, `auto_report_ai`, `auto_report_di`, `return_time`, `timeout`) are
validated through their `SettingSpec`: the value is rejected before a frame, snapped to the
reported step when accepted, and written in register steps. The value read back is checked against
the written one exactly by the write path; `SettingSpec.matches()` is available to callers that
compare physical values with the half-step tolerance.

### 5.3 Address and link changes

`SettingsBlock.set_address()` checks the family's address range and writability. If
`address_applies_immediately` is true, the write is not verified through the current unit (the
device already expects the new address); otherwise the block reads back through the current unit.
`set_link()` writes the baud and/or parity code and verifies the register codes. Whether a new
baud rate or address needs a power cycle is described by the family flags and device facts; the
library does not power-cycle anything.

### 5.4 Message spacing

`message_spacing_ms` is a transport pacing hint: the library passes it to
`ModbusUnit.set_message_spacing(seconds)` and exposes it on the settings block. It is not written
to a device register and does not change any block's decoding. `0` removes a previously set pause;
`None` at construction leaves the transport untouched. Values outside `0..60000` or a non-integer
raise `ValueError`.

## 6. Extending the library

A new family is a new package under `src/eletechsup_modbus_library/families/family_<key>/` with:

1. `const.py` — its register window and family constants;
2. `components.py` — declarative `Component` classes from `modbus-connection.model` with
   `register_ranges` and `raw_register` fields;
3. `layout.py` — a `build(unit, profile) -> Blocks` function choosing the block classes;
4. `family.py` — the `DeviceFamily` instance;
5. `profiles.py` — `DeviceProfile` instances with the channel specs;
6. optional `blocks.py` — a subclass only when behaviour differs from the core block (for example
   firmware detection, command registers or extra settings).

The family package is exported from `families/__init__.py`, and its profile tuple is added to
`registry._BUILTIN_PROFILES`. `DeviceFamily` and `DeviceProfile` validation are the gate before a
profile reaches a device object. The family's device facts belong in `docs/<key>/DEVICE-FACTS.md`;
the protocol probing plan belongs in `docs/<key>/BENCH-PLAN.md`.

The library deliberately keeps channel composition and register layout in family packages instead
of branching inside `EletechsupDevice`. A new model with the same register map is usually a new
`DeviceProfile` only; a family with a different map or different wire semantics adds components,
blocks or both.

## 7. At a glance

- Static data: `DeviceFamily` → one or more `DeviceProfile` → channel specs.
- Registry: `PROFILES` is immutable; lookups are by family, model or Product ID.
- Runtime: `EletechsupDevice` → `Blocks` → family-built `Block`s → `ComponentGroup` → `ModbusUnit`.
- Access: blocks expose typed operations; channels expose one value with a block-backed setter.
- All I/O is async; no connection ownership, no background tasks, no clamping, explicit polling
  and verified writes where the protocol promises read-back.
