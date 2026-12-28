# Changelog

## 0.20.0 - 2026-12-29

The N4DAC02 two-channel voltage output is supported, and the public names now state signal
direction.

- Added `AnalogOutputSpec`, `AnalogOutputChannel` and `AnalogOutputBlock`; `DeviceProfile.analog_outputs`
  and `EletechsupDevice.analog_outputs` expose writable voltage setpoints separately from measured
  analog inputs.
- Added the `n4dac02` family and the `N4DAC02` profile. `out_1`/`out_2` accept 0.05–5.40 V and
  0.10–10.25 V with a channel scale of 0.01 V; coefficients accept `0..65535`; addresses 1–254 apply immediately,
  speed codes 0–4 need a power cycle and code 5 is a factory reset. `.value` is the stored setpoint,
  not a measured output, and coefficients are read on demand.
- **Breaking:** renamed `AnalogBlock` → `AnalogInputBlock`, `AnalogChannel` → `AnalogInput`,
  `PwmBlock` → `PwmOutputBlock`, `PwmChannel` → `PwmOutput`, `AnalogChannelSpec` → `AnalogInputSpec`
  and `PwmChannelSpec` → `PwmOutputSpec`. Also renamed `Blocks.analog`/`.pwm` and
  `EletechsupDevice.analog`/`.pwm` to `analog_inputs`/`pwm_outputs`, and
  `DeviceProfile.pwm_channels` to `pwm_outputs`. There are no compatibility aliases: update imports,
  attribute access and profile code.

## 0.19.0 - 2026-12-22

Numeric settings now have a public description that integrations can use to build entities.

- `SettingSpec` describes a writable numeric setting: name, address, physical and register bounds,
  step, unit, integer flag, `coerce()` and `matches()`.
- `SettingsBlock.writable_fields()` returns the settings a block can write, in register order:
  auto-report periods, answer delay and the PTDNC04 timeout where the family has them. The 10IOAXX
  answer delay is built from the detected firmware, so its step and bounds follow the firmware.
- The numeric setters validate through the same descriptions; they still raise
  `ValueOutOfRangeError` before a frame and confirm writes by reading the block back.

## 0.18.2 - 2026-12-15

The slow 10IOAXX firmware is detected again: it answers the probe write with echo 0, which the
transport rejects as a protocol error.

- `async_detect_firmware` catches `ModbusProtocolError` from `write_register(0x00FC, 26)` and
  decides from the readback of `0x00FC` instead: 26 is fast, 0 is slow, anything else raises
  `ValueNotStoredError`. The original value is still restored and verified in `finally`.
- Other transport errors are not swallowed; a timeout while probing is propagated after the
  original value is restored.

## 0.18.1 - 2026-12-15

10IOAXX firmware detection no longer depends on response time.

- The variant is read from the behaviour of the answer-delay register `0x00FC`: a value above 25
  is already the fast firmware; otherwise writing 26 reads back 26 on the fast firmware and 0 on
  the slow one. The original value is restored and verified by reading it back. A value other than
  26 or 0 raises `ValueNotStoredError`; the restore still runs in `finally`.
- This removes the median-of-three timing detection, including the timing constants and the
  dependence on `message_spacing_ms`, master speed and bus traffic.

## 0.18.0 - 2026-12-15

The 25IO command sets now use the names from the official manual: **Default** (M0 open) and
**M0 Shorted** (M0 closed).

- `CommandSet.DEFAULT` and `CommandSet.M0_SHORTED` replace `COMMANDS` and `COILS`;
  `command_set` returns `default` or `m0_shorted` instead of `commands` or `coils`. There are no
  aliases: the old member names and values are removed.
- `docs/25io/DEVICE-FACTS.md` names the modes **Default** and **M0 Shorted** and shows both jumper
  positions with pictures from the official manual; the README describes the family the same way.

## 0.17.1 - 2026-12-15

The README is now an overview of the library rather than a dump of every model and register map.

- The PyPI page lists the twelve supported families with small illustrations, describes the common
  capabilities, keeps the installation, a short usage example and the dependency bound, and links
  to the documentation.
- The detailed family notes, register maps and protocol research stay in the `docs/` directory;
  small family thumbnails were added to `docs/images/`.
- Each thumbnail in the README links to the full-size photograph of its family.

## 0.17.0 - 2026-12-15

The inter-frame pause can be asked for explicitly, to stop the slow 10IOAXX firmware from losing
the RS485 link under steady polling.

- `EletechsupDevice(..., message_spacing_ms=100)` passes the pause to the unit's
  `set_message_spacing` in seconds; the default `None` leaves the transport setting untouched.
  `set_message_spacing(milliseconds)` changes it at runtime, and `message_spacing_ms` exposes the
  value for diagnostics. Values are whole milliseconds 0–60000.
- The 10IOAXX firmware detection waits longer than the configured pause before each timed read, so
  the transport's own wait is not mistaken for the module's response time.
- The 10IOAXX facts now record rare freezes on a live Home Assistant and the stock modbus
  integration fix (`message_wait_milliseconds: 100`), and that the module keeps switching relays
  while only its RS485 link stops answering.

## 0.16.0 - 2026-12-15

The 25IO family: 8, 16 and 32 inputs and field outputs, with two command sets behind the M0 jumper.

- `25io` family and three profiles: `25IOA08` (Product ID 2508), `25IOB16` (2516) and `25IOC32`
  (2532). Address 1–63 by switches, Product ID in `0x00F7`.
- `DualCommandSetDigitalBlock` probes `FC01` once and speaks the detected set: command registers
  `0x0100`/`0x0200` with masks `0x0070`/`0x00C0`, or coils with masks `0x0080`/`0x0090`. The result is
  exposed as `command_set` (`commands`/`coils`) for diagnostics, and `async_detect_command_set()`
  probes again after the jumper changes.
- A write is confirmed by reading the mask back; `send_command` maps the shared `DOControlCommand`
  codes and is refused in the coil set before a frame.
- Settings: auto-report, relation 0–5, factory reset `0x00FB = 0`, read-only DIP address, baud codes
  0–7, parity 0/1/2 = none/even/odd, answer delay with a 1 ms step limited to 255 because the device
  reads the register back as a byte.
- `COMMAND_REGISTER_CODES` moved to the package root and is shared by RYR and 25IO.

The constants module is tidied; the renamed names are not aliased.

- `SETTINGS_*` names the service window, `OUTPUT_MASK_REGISTER` and `INPUT_MASK_REGISTER` name the
  state masks, `OUTPUT_REGISTER_START` the output register, `BAUDRATE_BY_CODE` and `CODE_BY_BAUDRATE`
  name the direction of each table, `MAX_WORD` and `WORD_SIGN_BIT` the word bounds.
- Family keys, the temperature enums and `CorrectionKind`/`ResetStyle` moved into their family
  packages; the public enums are still importable from the package root.
- Every family declares its own answer-delay step and limit in its `const.py`; `DeviceFamily`
  requires the limit. `MAX_RETURN_TIME_STEPS` and `MAX_RETURN_TIME_MS` are gone, and the family
  components validate a word instead of duplicating the family limit.
- The nine copies of `WORD_MAX` and the local `_word` helpers are replaced by `MAX_WORD` and
  `values.register_word`.

The 10IOAXX family supports both of its firmwares.

- `IOAXXSettingsBlock` detects the firmware variant by timing three product reads: the fast firmware
  answers in 12–23 ms, the slow one in 92–132 ms. Nothing is written; the result is exposed as
  `firmware` (`fast`/`slow`) and `return_time_step_ms` for diagnostics.
- The answer delay is always in milliseconds: 0–1000, with 1 ms steps on the fast firmware and 40 ms
  steps on the slow one; `set_return_time` rounds to the step and returns the applied value.

## 0.15.0 - 2026-12-13

The settings block is a class hierarchy. Breaking: `SettingsBlock.write` and `SettingsBlock.raw` are
gone, so a setting is reached by its typed member and never by a field name.

- `SettingsBlock` keeps the settings window, the read-back verification and the connection parameters:
  `address`, `set_address`, `baudrate`, `parity`, `set_link`, `return_time_ms`, `set_return_time`,
  `factory_reset` and `product_id`.
- `AutoReportSettingsBlock` adds `auto_report_seconds` and `set_auto_report`;
  `DualAutoReportSettingsBlock` adds the separate analog and discrete periods;
  `RelationSettingsBlock` adds `relation` and `set_relation`.
- A family that introduces its own setting extends one of them: `PT21A01SettingsBlock`
  (`temperature_unit`, `set_temperature_unit`), `PTDNC04SettingsBlock` (`resolution`, `set_resolution`,
  `timeout`, `set_timeout`), `IOAXXSettingsBlock` and `R4D7G04SettingsBlock`. A family without its own
  settings uses a base class, so the type of `device.settings` is the list of settings the family has.
- `SettingsBlock.write(field, value)` and `SettingsBlock.raw(field)` are removed. Reading a raw word for
  diagnostics is `device.async_read_raw()`.
- `AnalogChannelSpec.scale_setting` (a field name) is removed: the analog block takes a typed `scale`
  reader, so the PTDNC04 decode asks the settings block for its resolution.
- `TemperatureUnit` and `TemperatureResolution` enums describe the two family settings that were raw
  integers.
- The frames are unchanged: every write is still one register plus a read-back of the window.
- `DeviceFamily.has_return_time` says whether the family has the answer-delay register; it is `False`
  for `PTA9B01` and its clone, so a caller does not create a setting that can never be read or written.

## 0.14.0 - 2026-12-13

The library model is rebuilt around blocks and channels. This release is breaking: the old device
methods, `Layout`, `SettingsSnapshot` and hardware variants are gone, and the register maps, codes,
checks and error messages are unchanged.

- A device is now a set of blocks: `digital`, `analog`, `pwm`, `settings` and `service`. A block the
  family does not have is `None` instead of a stub that raises. `build(unit, profile)` replaces the
  `Layout` class, and `DeviceFamily.build` holds it.
- Channels are objects: `device.digital.outputs[i].value` and `.set(True)`,
  `device.analog.inputs[i].value` and `.correction`, `device.pwm.outputs[i].frequency` and `.duty`.
  The channel tuples stay plain tuples, so an index outside them raises the standard `IndexError`; the
  block methods that take a channel number (`write_output`, `write_correction`, `write_frequency`,
  `send_command`) raise `ChannelOutOfRangeError` before a frame.
- One `await device.async_update()` reads every block that exists; `async_update(block)` reads one.
  A block that fails does not stop the others, and the first error is raised after all are tried.
- The `analog` block owns the measurement and the corrections of a channel. The regular poll reads only
  the measurements; corrections are read by `async_update_corrections()` and right after a write, so the
  number of frames per poll stays the same as before.
- The settings block replaces the snapshot: `device.settings` exposes `address`, `baudrate`, `parity`,
  `return_time_ms`, `relation`, the auto-report periods and `product_id`, plus `set_address`,
  `set_link`, `set_return_time`, `set_relation`, `set_auto_report*` and `factory_reset`.
- A settings field without a setter is written by name: `await device.settings.write("temperature_unit",
  1)`. The component validator still checks the value and the block still reads the window back, so a
  family field such as the PT temperature unit or the PTDNC04 resolution stays writable.
- `device.async_read_raw()` reads the registers straight from the unit, so a diagnostic dump does not
  replace cached values and does not notify listeners.
- Hardware variants are removed: `variants`, `ensure_variant` and `UnknownVariantError` are gone. A
  documented difference that changes neither the map nor the decode stays a documentation fact; a
  different range is a profile.
- `has_service_block` is removed: whether a family has a settings block now follows only from its
  `build()`, so there is no second source of truth to drift. A family whose map has no settings block
  simply builds none, and `device.settings` is `None`.
- `AnalogChannel` and `PwmChannel` in the profile are renamed to `AnalogChannelSpec` and
  `PwmChannelSpec`; the runtime channel objects take the plain names.
- The register-value validator is one function, `register_word`, instead of a copy per family.
- Channel commands are one operation on the digital block: `device.digital.send_command(channel,
  command, delay_seconds=...)`. `DOControlCommand` is family-independent, so the method exists on every
  digital block; RYR maps it to its command registers, and a family whose channels are plain coils
  refuses the call with `UnsupportedOperationError` before a frame.

## 0.13.0 - 2026-12-12

The PWM8A04 three-channel PWM generator is supported: two setpoint blocks, one write per setpoint
with a read-back, and a family flag that says the setpoints do not survive a power cycle.

- New family `pwm8a04` with a single profile `PWM8A04`: three PWM channels on `P1`–`P3`, each with a
  frequency and a duty cycle. The board ships in six builds, but they differ in pins, supply and the
  RS485/TTL232 transceiver, not in the register map, so the library has no variants and supports the
  RS485 builds only. There is no Product ID.
- New profile field `pwm_channels` (`PwmChannel`) describes each channel: terminal, frequency limits
  and duty limits. A PWM channel is neither a relay nor an analog input: it carries two numbers.
- Frequencies live in `0x0000–0x0002` and duty cycles in `0x0070–0x0072`; they are read as two `FC03`
  requests by `async_update_pwm()` and exposed through `pwm_frequency()` and `pwm_duty()`.
- One setpoint is one `FC06` write, verified by reading the block back: `async_set_pwm_frequency()`
  and `async_set_pwm_duty()` raise `ValueNotStoredError` when the device answers with another value.
  `FC16` is not used: the device applies the valid values of a group even when it answers exception
  03 for an invalid one, so a group write can leave half the block changed.
- Frequency 0–20000 Hz (zero holds the channel low, which is how a channel is switched off) and duty
  0–100 %; values outside the channel limits are refused before a frame. The device runs about 0.18 %
  low on every frequency; the library returns what was set and does not compensate.
- Settings are one window `0x00FB–0x00FF` (reset, delay, address, speed, parity). The address is
  1–247 and applies immediately; speed and parity apply after a power cycle. Parity is declared from
  the device, not from the manual: code 1 is even and code 2 is odd. The delay counts 1 ms steps up
  to 1000 ms, and a larger value is refused because the device would silently clear the register.
- `DeviceFamily` gains `setpoints_volatile` (`False` by default): the family reports that written
  setpoints are lost when the power goes away, and that the module starts generating 1000 Hz / 50 %
  immediately after power-up. A caller has to write the setpoints again after every reconnect.
- Factory reset is a zero written to `0x00FB` at the module address; it takes effect immediately, so
  it is not verified by a read. Any other value is refused before a frame.
- Channels are not synchronous: channel 2 lags channel 1 by about 62 µs and channel 3 by about
  124 µs, independent of frequency and duty cycle. The library documents this and does not compensate.

## 0.12.0 - 2026-12-12

The N43VD04 four-channel voltage meter is supported: three ranges, one `FC03` block, a
device-applied coefficient and a speed-code reset.

- New family `n43vd04` with profiles `N43VD04 5 V`, `N43VD04 10 V` and `N43VD04 20 V`. The version is
  not readable over the bus, so it is chosen by the board marking. There is no Product ID.
- Measurements are four unsigned words in `0x0000–0x0003`, read in one `FC03` request and decoded as
  `raw / 100` V. Values above the nominal range are returned, not clamped; the 10 V version saturates
  near 13.22 V. Reverse polarity has no sign bit and can look like a positive voltage.
- The coefficient `0x0070–0x0073` is applied by the device and read back; the library does not
  multiply the measurement again. A correction of 1250 turns raw 498 into 624 (6.24 V).
- Settings are one window `0x00FB–0x00FE` (reset, delay, address, speed); `0x00FF` and parity do not
  exist on the tested module. Address 1–254 applies immediately; speed and the 40 ms delay steps apply
  after a power cycle.
- Factory reset is speed code 5 in `0x00FE`; it reads back as 5 before the restart and returns address
  1, 9600, delay 0 and coefficients 1000 after it. Codes 6–10 are normalized by the device to 5 and
  are rejected by the library. `0x00FB = 0` on the module address is not a reset.
- The 10 V version was checked on a live module; 5 V and 20 V come from the documentation. No
  dependency change: the `modbus-connection` floor stays 4.12.4.

## 0.11.0 - 2026-12-11

The N4AIA analog input family is supported: 8, 16 or 24 channels, one `FC04` block and a
device-applied coefficient.

- New family `n4aia` with profiles `N4AIA08` (8 current, Product ID 2508), `N4AIB16` (15 current and
  one 0–30 V, 2516) and `N4AIC24` (22 current and two 0–30 V, 2524).
- Measurements are read from `FC04` `0x0000–0x0017` in one request per model; the holding mirror
  `0x00A0` is not polled. Channels are repeating arrays, so the model profile decides whether 8, 16
  or 24 words are read.
- Values decode as `raw / 100` and are not clamped: 2142 is returned as 21.42 mA. Reverse current
  produces 0 or 2142, never a synthesized negative value.
- The coefficient `0x00C0–0x00D7` is applied by the device; the library reads it back and must not
  multiply the measurement again. The coefficients are reset to 1000 by the factory reset.
- Settings live in two windows, `0x00F6–0x00F7` and `0x00FB–0x00FF`; the address applies immediately,
  speed and parity after a power cycle. Reset is `0x00FB=0` on the module address, not a broadcast.
- N4AIA08 was checked on a live module; N4AIB16 and N4AIC24 are documented only. No dependency
  change: the `modbus-connection` floor stays 4.12.4.

## 0.10.0 - 2026-12-10

The RYR relay line is supported: 4/8/16/32 relays without inputs, a state mask, coils, command
registers and a five-register settings block.

- New family `ryr` with profiles `RYR404A` (4), `RYR408B` (8), `RYR416C` (16) and `RYR432D` (32).
  There is no Product ID register, so the model comes from the board marking.
- State is read from `0x0080`, plus `0x0081` on RYR432D. `digital_outputs_mask` joins both words into
  one 32-bit value; a whole-mask write is one FC06 register write, or one FC16 write of two registers
  on RYR432D, and is confirmed by reading the state.
- A single relay is one FC05 coil write, so neighbouring relays are never rewritten.
- `DOControlCommand` names the family-independent digital-output commands: `ON`, `OFF`, `TOGGLE`,
  `INTERLOCK`, `MOMENTARY`, `DELAY` and the global `ALL_ON`/`ALL_OFF`. The RYR layout maps them to its
  own register codes (`DELAY` becomes `0x0600 | seconds`, 0–255); the family-specific mapping is not
  part of the public API. The public method is `async_send_digital_output_command()`; the caller
  passes the channel, including for the global commands, which are documented on channel 1 but affect
  all outputs. Commands are not read back, because momentary, interlock and delay change state later.
- Settings are one request for `0x00FB`–`0x00FF`: reset, return time, address, speed and parity. The
  return time counts 40 ms steps up to 25; parity is 0 none, 1 even, 2 odd. Address and speed come
  from DIP switches and are read-only. Reset writes 0 to `0x00FB` on the module address; the broadcast
  `0xFF` reset is not exposed.
- `DeviceFamily` gains `baudrate_writable` (default `True`). A family with DIP speed refuses
  `async_write_link_settings(baudrate=...)` before a frame while parity remains writable.
- `Layout` gains optional `send_digital_output_command()`; the default raises
  `UnsupportedOperationError`, so mask families keep their typed refusal.
- RYR404A, RYR408B and RYR416C were checked on live modules; RYR432D is documented only, and its
  32-bit mask is covered by mock tests. Contacts of 408B/416C and the exact momentary/delay timing
  were not measured.
- No dependency changes: the `modbus-connection` floor stays 4.12.4.

## 0.9.1 - 2026-12-09

R4D7G04 now resets with speed code 8 sent to its own address, and the N4VIA02 documentation gains a
board photo.

- `async_factory_reset()` on R4D7G04 writes `0x00FE=8` to the module address: it no longer needs a
  temporary unit bound to `0xFF` and cannot reset other modules on the bus. The documented `FF` frame
  is not used.
- The `reset_unit` parameter stays in the signature for families that need a special unit; R4D7G04
  accepts and ignores it.
- `baudrate_code` accepts 0–8 (8 is the reset); the public speed choice still stops at 115200.
- No other API changes.

## 0.9.0 - 2026-12-09

The measurement-only N4VIA02 is supported: two voltage and current channels, three current-range
profiles and absolute write-only calibration.

- New family `n4via02` with three profiles: `N4VIA02 1 A`, `N4VIA02 2 A`, `N4VIA02 5 A`. The current
  range is chosen from the board marking (shunt `R100`/`R050`/`R020` and the soldered jumper), because
  the module has no Product ID register.
- Currents are read from `0x0000`–`0x0001` and voltages from `0x0020`–`0x0021` in two requests: the
  map has no gap-free window, and a single read of an odd address returns its even neighbour.
- Calibration on `0x0040`/`0x0041`/`0x0060`/`0x0061` is absolute and write-only; the library passes
  any 16-bit word, and the integration warns that a wrong value spoils the channel.
- Reset is an address-based write to `0x00FB`; the factory defaults and the factory calibration apply
  only after a power cycle, the hardware `RES` behaves the same, re-writing the address and speed
  before the reboot does not preserve them, and the broadcast `0xFF` frame is not exposed.
- `FC16` block writes are supported for `0x00FC`–`0x00FF`; a block that includes `0x00FB=0` resets the
  module, so the whole `0x00FA`–`0x00FF` block is not written in one frame.
- The undocumented block `0x00A0`–`0x00A3` is declared as a separate component and is not polled.
- The 0–2 A profile was verified on a live module (scale to 2104 mA, saturation 2104); the 0–5 A
  profile still comes from the documentation.
- No dependency changes: the `modbus-connection` floor stays 4.12.4.

## 0.8.0 - 2026-12-06

Each documented temperature range is now a profile of its own, and the nominal limits live on the
analog channel. The variant mechanism is left for what it describes best: a map change or the sensor
type.

- **Profiles per range**: `PT21A01 A`, `PT21A01 B`, `PT22B01 A`, `PT22B01 B`, `PTA9B01 A`,
  `PTA9B01 B`, `PTDNC04 A`, `PTDNC04 B`. The range is part of the model name the registry, an entry
  and the device card carry.
- `AnalogChannel` gains `minimum` next to `maximum`: the documented nominal limits, which the library
  never clamps to. A channel whose limits have no width is rejected.
- `DeviceProfile.temperature_ranges` and `temperature_range()` are removed: a caller reads the limits
  from the channel it already has.
- The sensor type of PTDNC04 is now the profile variant (`PT100` or `PT1000`).
  `sensor_types`, `ensure_sensor_type()`, `UnknownSensorTypeError` and the `sensor_type` parameter of
  `EletechsupDevice` are removed; `variant` remains the one hardware choice.
- **Breaking:** the names above and the removed API change what a caller imports. Existing
  10IOAXX/R4D7G04 profiles and all register maps are unchanged.
- No dependency changes: the `modbus-connection` floor stays 4.12.4.

## 0.7.0 - 2026-12-06

Hardware variants the protocol cannot see become part of the profile: the temperature range of a
reader and, for PTDNC04, the sensor type. The library stores the choice, validates it and hands the
nominal range to the caller; it still does not guess the variant or declare a sensor fault.

- `DeviceProfile` gains `sensor_types` and `temperature_ranges`. A variant may now change only the
  nominal range, and `temperature_range(variant)` returns its documented bounds or `None` — never
  another variant's range.
- `ensure_sensor_type()` validates a type the way `ensure_variant()` validates a variant;
  `UnknownSensorTypeError` names the model, the rejected type and the declared set.
- `EletechsupDevice` accepts `sensor_type` and exposes it; both choices are checked before the first
  frame.
- `PT21A01` / `PT22B01`: variants A (−40…+220 °C) and B (−40…+500 °C), selected by the M0 jumper.
- `PTA9B01`: variants A (−20…+400 °C) and B (−20…+220 °C), selected by the A/B/C/D jumpers; the clone
  declares neither variants nor sensor types, because it has no jumpers or markings.
- `PTDNC04`: variants A/B and sensor types `PT100`/`PT1000`, set by jumpers M0/M1; the documented
  ranges are −40…+220 °C for A and −40…+500 °C for B.
- Live checks recorded in `docs/`: an open input and a short circuit clamp to the same lower edge
  (~820 Ω / −45.6 °C on PT1000 A, ~81–84 Ω / −41…−48 °C on PT100 A), so the library does not
  distinguish them and does not report a fault. Version B ranges are documented, not measured.
- No dependency changes: the `modbus-connection` floor stays 4.12.4.

## 0.6.0 - 2026-12-05

Temperature readers arrive: PT21A01/PT22B01, PTDNC04 and PTA9B01 with its unmarked clone. They reuse
the family/profile model: temperature and resistance are analog channels, and calibration is written
without a read-back where the device cannot confirm it.

- `PT21A01` / `PT22B01`: one PT100 channel, settings `0x00F9`–`0x00FF`, absolute write-only
  corrections, address 1–254 applied immediately, reset frame on 0xFF or the module address (code 8
  in the speed register resets too).
- `PTDNC04`: four PT100/PT1000 channels, settings `0x00F3`–`0x00FF`, `0x00F5` selects 0,1 or 0,01 °C,
  absolute write-only corrections, address 1–247; reset by `0xFB` on the module/`0xFF`, code 8 in
  `0x00FE` or RES clears settings and corrections.
- `PTA9B01`: compact `0x0000`–`0x0006` map, no service block, no parity or return-time register,
  absolute write-only corrections; code 5 in `0x0003` clears settings and corrections after a power
  cycle, while code 5 on `0xFF` does not reset.
- `PTA9B01 clone`: same map, but corrections are offsets and code 5 selects 115200 instead of resetting;
  codes 6–16 are ignored and the clone has no software reset.
- **Breaking:** `MAX_MODBUS_ADDRESS` is now 254 (PT21A01 documents 1–254). Existing families keep their
  narrower ranges: 10IOAXX 1–63, R4D7G04 1–248, PTDNC04/PTA9B01 1–247.
- `CorrectionKind.OFFSET` and `DeviceFamily.correction_readback`: a write-only correction sends one
  frame and is not checked by reading the register back. Repeated writes accumulate in the device's
  multi-point calibration; the library stores no points.
- `DeviceFamily` gains `reset_style` (`FRAME`/`SPEED_CODE`/`NONE`) and `reset_code`; an empty
  `parity_codes` map means the family has no parity register.
- `AnalogChannel` gains `scale_setting`/`scale_values`, so a channel can take its scale from a settings
  register; the device passes the current value when decoding.
- `EletechsupDevice` exposes temperature/resistance through the existing analog API and refuses parity,
  return time or reset operations the family does not have.
- Documentation: live-check facts, research logs, images and probes for `pt21a01`, `ptdnc04`, `pta9b01`.
- No dependency changes: the `modbus-connection` floor stays 4.12.4.

## 0.5.0 - 2026-12-03

The second family, R4D7G04, adds analog inputs and corrections, and the family code moves into
per-family packages.

- `R4D7G04`: four relays, two discrete inputs and three analog inputs (I1 current, V1 0–10 V,
  V2 0–24 V). It has no Product ID, a writable address (1–248, applied immediately), a 40 ms
  answer-delay step with a 25-step limit, reordered parity codes (1 = even, 2 = odd), a factory reset
  frame that targets 0xFF (not the standard broadcast 0), and separate analog/discrete auto-report
  periods.
- `AnalogChannel` grew `key`, `terminal` and `maximum`; channels are identified by terminal (`i1`,
  `v1`, `v2`), not by quantity, so two voltage inputs stay two channels.
- `DeviceFamily` grew `has_product_id`, `address_applies_immediately` and `reset_unit_id`;
  a profile without product IDs is accepted only when its family says the register does not exist.
  `MAX_MODBUS_ADDRESS` is now 248, the documented R4D7G04 limit.
- **Breaking:** `MaskRegistersLayout` is now `IOAXXLayout`; `State`, `Settings` and `OutputMask` are
  `IOAXXState`, `IOAXXSettings` and `IOAXXOutputMask` in `families/family_10ioaxx/components.py`.
  `components.py` and `families.py` are gone; each family owns a package.
- `EletechsupDevice` takes a `reset_unit` argument for the reset frame that targets a special address;
  calling it without the unit raises `ResetUnitRequiredError`, which names the model and the required
  address. The address write skips the read-back when it applies immediately, and the object exposes
  `async_update_analog()`, `async_update_corrections()`, `analog_input()`, `correction()` and
  `async_set_correction()`.
- Documentation: `docs/r4d7g04/` with facts, the research log and the live-check scripts.
- No dependency changes: the `modbus-connection` floor stays 4.12.4.


## 0.4.0 - 2026-12-01

The answer delay now has a per-family limit: the register stores family steps, and the documents disagree
on how many it holds.

- `DeviceFamily.max_return_time_steps` declares how many values the delay register keeps: 255 for 10IOAXX
  (the range the live modules showed) and 25 for the 40 ms families, whose documents promise 0…25 and
  1000 ms. The field is validated as 1…65535, because a wider register than one byte is possible.
- `EletechsupDevice` checks a delay against that limit before a frame: a family that stores 0…25 rejects
  26…255 instead of writing a value its register does not keep. A read stays a fact — a register value above
  the limit is returned as it is.
- `MAX_RETURN_TIME_STEPS` (255, the widest register the library knows — one byte) replaces the misnamed
  `MAX_RETURN_TIME_MS`, which remains as an alias; `MAX_RETURN_TIME_LIMIT` (65535) is the upper bound of the
  family field.
- `docs/FAMILIES.md` lists the step and the register limit per family, including the PT documents that
  promise 1000 ms at 1 ms per step and the PTDNC04 document that says both 0…25 and 0…1000 ms.
- No dependency changes: the `modbus-connection` floor stays 4.12.4.

## 0.3.0 - 2026-12-01

Families are described once, and a family decides which baud rates exist; a model's profile points at
its family and declares only what differs.

- `DeviceFamily` describes a line: the register-map layout, parity codes, the return-time step, the baud
  rates, the address range and its writability, the power-cycle behaviour, the service block and the
  correction kind. Its values are validated when the family is created.
- `DeviceProfile` references a family and keeps only model facts: name, product IDs, channel counts,
  analog channels and hardware variants.
- `families()`, `family_for(key)` and `profiles_for_family(key)` answer before a model is chosen, so a
  form can offer the family's baud rates and address range; `build_registry()` rejects two descriptions
  of one family key.
- Writing a baud rate outside the family's set raises `UnsupportedValueError` listing that set, before
  any frame; a register code outside the set reads as `None` instead of a rate from the global table.
  A family whose address is set by switches refuses `async_write_bus_address()` with
  `UnsupportedOperationError` before a frame.
- Removed: `baudrates_for_family()`, `MIN_ADDRESS`, `MAX_ADDRESS`, and the family fields on
  `DeviceProfile`. Use `family_for(key).baudrates`, `family.min_address`/`max_address` and
  `profile.family.*`.
- No dependency changes: the `modbus-connection` floor stays 4.12.4.

## 0.2.0 - 2026-11-30

Fixes found by the verification passes over 0.1.0, and the change narrowed to what the library
actually implements: requirements for families that do not exist yet moved to the changes that will
bring those families.

- A diagnostics dump reads registers directly: it no longer replaces the values shown by the
  entities and no longer notifies listeners.
- The whole-mask write is verified by reading the state back; a device that keeps another mask raises
  `ValueNotStoredError`.
- Input and output channel bounds are checked against their own counts, so models with unequal
  counts are served correctly.
- `ValueNotStoredError` for the bus address reports the field as `bus_address`; link settings report
  register codes, and `stored` may be `None` when the device reports no value at all. A read that
  failed is a transport error and never turns into a not-stored result.
- A baud rate outside the protocol raises `UnsupportedValueError` listing the supported rates instead
  of a range error.
- Settings operations on a model without the settings block raise `UnsupportedOperationError` from
  the library hierarchy.
- The hardware variant is passed to the layout, which is what decides what addresses mean in that
  variant.
- `Layout` is documented as a public extension point: custom layouts and profiles are supported, and
  a profile whose layout is not a `Layout` subclass is rejected.
- The correction kind is declared once, on the profile: the per-channel field was a duplicate and is
  gone, and both kinds carry a description of what the device stores.
- Publishing is gated on the same quality checks as CI, and the release tag must match both
  `pyproject.toml` and `__version__`.
- The CI matrix reads the dependency floor from `pyproject.toml` instead of repeating it, upgrades
  the transport explicitly in the "latest" job, and prints the version it actually installed.
- The README link check reports how many links it verified and has its own tests.
- A settings poll now raises a refused read instead of dropping it, so a failed verification is a
  transport error and never turns into "value not stored".
- A diagnostics dump respects the register space a component declares, so input registers will be
  read from the input space when an analog family arrives.
- The release workflow reads both versions from the sources instead of importing the package, so the
  build job does not need the runtime dependency installed.

## 0.1.0

First release. The library covers the 10IOAXX family and is built so that other families are added as
new layouts, profiles and components rather than by editing this code.

- Profiles for 10IOA01, 10IOA02, 10IOA04, 10IOA08 and 10IOA12, with the register layout, parity
  codes, return-time step and product IDs.
- Registry lookup by model, by family and by product ID inside a family, because numeric product IDs
  repeat across families.
- Mask layout: output mask `0x0080` and input mask `0x0090` read as two single-register requests; the
  settings block `0x00F7`-`0x00FF` read as one request.
- Digital outputs written as single coils, so a write cannot revert a channel changed by somebody
  else; a whole-mask write is available separately and documented as destructive.
- Settings writes verified by reading the block back: relation, auto-report, return time, bus
  address, baud rate and parity. A device that acknowledges but keeps another value raises
  `ValueNotStoredError` instead of reporting success.
- Factory reset as a separate method without verification, because the device changes speed, parity
  and address after it.
- Errors carry the field, the requested value and the stored value; transport errors are not wrapped.
- Typed (`py.typed`), no Home Assistant dependency, no connection of its own.
