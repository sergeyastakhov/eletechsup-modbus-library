# eletechsup-modbus-library

Async Modbus RTU protocol library for Eletechsup modules. It owns the register map, the value
decoding and the write rules; it does not own the transport and does not depend on Home Assistant.

Eleven families are supported: **10IOAXX** — industrial IO modules with N opto-isolated inputs and N
relays on RS485 — **RYR** — 4/8/16/32-channel relay modules without inputs, controlled by per-channel
command registers — **R4D7G04** — four relays, two discrete inputs and three analog inputs (current,
0–10 V, 0–24 V) — the measurement-only **N4VIA02** with two voltage and current channels — the
measurement-only **N4AIA** with 8, 16 or 24 inputs — the measurement-only **N43VD04** with four
voltage inputs — the **PWM8A04** three-channel PWM generator — and the temperature readers
**PT21A01/PT22B01**,
**PTDNC04**, **PTA9B01** and its unmarked clone. A family is
described once: the register-map layout, the link parameters, the correction kind and the service block
live in a `DeviceFamily`, while each model's profile points at it and declares only what differs —
channel counts, product IDs, analog channels and PWM channels. Every documented measurement range
is a profile of its own (`PT21A01 A`, `PT21A01 B`, `N4VIA02 2 A`), so the nominal limits live on the
channel; there is no variant mechanism. A caller that builds a form before
reading a device asks `family_for("r4d7g04")` for the baud rates and the address range.

The device is a set of blocks, and a block is a set of channels. `digital`, `analog`, `pwm`, `settings`
and `service` exist only when the family has them, so a missing block is `None` rather than a stub;
`await device.async_update()` reads the ones that exist.

## Installation

```bash
pip install eletechsup-modbus-library
```

Python 3.14 or newer is required. The library builds on
[`modbus-connection`](https://pypi.org/project/modbus-connection/) and passes its tests on the
in-memory backend shipped with it.

## Usage

The caller owns the Modbus unit — a serial port, a TCP gateway, or the Home Assistant `modbus`
integration. The library never opens or closes a connection.

```python
from eletechsup_modbus_library import EletechsupDevice, Parity, RelationMode, require_profile

device = EletechsupDevice(unit, require_profile("10IOA04"))

await device.async_update()
first_relay = device.digital.outputs[0].value

await device.digital.outputs[0].set(True)
await device.settings.set_relation(RelationMode.INTERLOCKING_PAIR)

await device.settings.set_auto_report(0)  # 0 disables the unsolicited reports
await device.settings.set_return_time(20)  # answer delay, in the family's steps
await device.settings.set_link(baudrate=19200, parity=Parity.EVEN)
await device.digital.set_outputs_mask(0b1001)  # whole mask, verified by a read
await device.async_read_raw()  # raw registers for diagnostics, cache untouched
```

The RYR relay modules have no inputs. Their state is one mask (two on RYR432D), a single relay is a
coil, and a command register selects a mode such as toggle or a delayed switch:

```python
from eletechsup_modbus_library import (
    DOControlCommand,
    EletechsupDevice,
    Parity,
    require_profile,
)

device = EletechsupDevice(unit, require_profile("RYR416C"))

await device.async_update()  # 0x0080, or 0x0080-0x0081 on RYR432D
relay_three = device.digital.outputs[3].value

await device.digital.outputs[3].set(True)  # FC05, neighbours untouched
await device.digital.set_outputs_mask(0x000F)  # whole mask, verified by a read

await device.digital.send_command(3, DOControlCommand.TOGGLE)
await device.digital.send_command(1, DOControlCommand.DELAY, delay_seconds=2)
await device.digital.send_command(5, DOControlCommand.INTERLOCK)
# ALL_ON/ALL_OFF affect every output; the caller picks the channel.
await device.digital.send_command(0, DOControlCommand.ALL_OFF)

await device.settings.set_return_time(200)  # five 40 ms steps
await device.settings.set_link(parity=Parity.EVEN)
await device.settings.factory_reset()  # 0x00FB=0, addressed, no broadcast
```

`DOControlCommand` is family-independent; the RYR digital block translates it into the register codes above.
The method exists on every digital block, so a caller never probes for it: a family that supports only
some commands refuses the rest before sending a frame, and a family whose channels are plain coils
refuses every command with `UnsupportedOperationError`. `ALL_ON` and
`ALL_OFF` are documented on channel 1 (register 0 here) but affect every output: the API writes them
to the channel the caller passes, so channel 0 is a convenient canonical choice rather than a
requirement.

Commands that change a relay later -- momentary, interlock and delay -- are not confirmed by a read;
the next `async_update()` shows the result. The address and speed of RYR come from DIP switches:
`device.settings.set_address()` and `device.settings.set_link(baudrate=...)` refuse before a frame,
while parity remains writable. RYR432D is documented but has not been on the bench, so its 32-bit mask is
covered by mock tests only.

The R4D7G04 model adds analog channels, their corrections and a writable address:

```python
from eletechsup_modbus_library import EletechsupDevice, require_profile

device = EletechsupDevice(unit, require_profile("R4D7G04"))

await device.async_update()
current = device.analog.inputs[0].value  # I1, in mA; channels are keyed by terminal
voltage = device.analog.inputs[2].value  # V2, in V

await device.analog.inputs[0].set_correction(1250)  # 1000 means one to one
await device.settings.set_auto_report_ai(0)  # 0 disables the analog reports
await device.settings.set_auto_report_di(0)  # discrete reports have their own period

new_address = await device.settings.set_address(5)  # applies immediately
# The factory reset is speed code 8 sent to the module address:
await device.settings.factory_reset()
```

The N4VIA02 measures voltage and current on two channels and has no outputs. Its current range is a
profile chosen from the model marking; the shunt value and the soldered jumper are an undocumented
fallback for a worn-off marking, not a contract. Calibration is a single absolute value written
without read-back:

```python
from eletechsup_modbus_library import EletechsupDevice, require_profile

device = EletechsupDevice(unit, require_profile("N4VIA02 2 A"))
await device.async_update()  # two requests: 0x0000 x2 and 0x0020 x2
current = device.analog.inputs[0].value  # I1-/O1-, in mA, signed
voltage = device.analog.inputs[2].value  # I1±, in V
await device.analog.inputs[0].set_correction(1200)  # wrong values spoil the channel
```

The N4AIA measures 8, 16 or 24 analog inputs and has no outputs. Measurements are read from `FC04` in
one request per model; the holding mirror `0x00A0` is not polled. The coefficient is applied by the
device, so the library decodes the returned word and must not multiply it again:

```python
from eletechsup_modbus_library import EletechsupDevice, require_profile

device = EletechsupDevice(unit, require_profile("N4AIA08"))
await device.async_update()  # one FC04 request: 0x0000 x8
current = device.analog.inputs[0].value  # I1, in mA
await device.analog.inputs[0].set_correction(1250)  # device applies +25 %
```

N4AIA08 is checked on a live module; N4AIB16 and N4AIC24 come from the documentation. Values above the
nominal 20 mA are returned, not clamped: the ADC saturates at 2142 counts instead of 2000.

The N43VD04 measures four voltages and comes in 5 V, 10 V and 20 V versions. The version is not
readable over the bus, so it is chosen by the profile (`N43VD04 10 V`). The four words are one `FC03`
request; the coefficient is applied by the device. The address applies immediately, speed and delay
after a power cycle, and the factory reset is speed code 5:

```python
from eletechsup_modbus_library import EletechsupDevice, require_profile

device = EletechsupDevice(unit, require_profile("N43VD04 10 V"))
await device.async_update()  # one FC03 request: 0x0000 x4
voltage = device.analog.inputs[0].value  # V1, in V
await device.analog.inputs[0].set_correction(1250)  # device applies +25 %
await device.async_factory_reset()  # 0x00FE = 5, takes effect after a restart
```

The 10 V version is checked on a live module; the 5 V and 20 V versions come from the documentation.
The module saturates near 13.22 V on the 10 V version, above the nominal 10 V, and the library does
not clamp it. Reverse polarity is not detectable: the word is unsigned and can look like a positive
voltage.

The PWM8A04 is an output: three channels, each with a frequency (0–20000 Hz) and a duty cycle
(0–100 %). Frequencies and duty cycles are two `FC03` blocks; one setpoint is one `FC06` write,
checked by reading it back. The frequency and duty cycle do not survive a power cycle, and the module
starts generating 1000 Hz / 50 % as soon as it is powered, so the caller has to write the setpoints
again after every reconnect:

```python
from eletechsup_modbus_library import EletechsupDevice, require_profile

device = EletechsupDevice(unit, require_profile("PWM8A04"))
await device.async_update()  # two FC03 requests: 0x0000 x3 and 0x0070 x3
frequency = device.pwm.outputs[0].frequency  # P1, in Hz
await device.pwm.outputs[0].set_frequency(1500)  # one FC06, verified by a read
await device.pwm.outputs[0].set_duty(37)  # one FC06, verified by a read
```

The family reports `setpoints_volatile = True` so a caller can tell that it must restore the setpoints
itself. The zero frequency is legal and holds the channel low, which is how a channel is switched off.
The channel phase is not adjustable: channel 2 lags channel 1 by about 62 µs and channel 3 by about
124 µs, so the three channels are not synchronous.

The temperature readers expose temperature and resistance as analog channels. Corrections are
absolute for PT21A01/PTDNC04/PTA9B01, offset for the clone, and are written without read-back:

```python
from eletechsup_modbus_library import EletechsupDevice, require_profile

device = EletechsupDevice(unit, require_profile("PTDNC04 A"))
await device.async_update()  # settings 0x00F3-0x00FF, then the eight channels
temperature = device.analog.inputs[0].value  # t0, in °C; 0x00F5=1 selects 0.01 °C
resistance = device.analog.inputs[1].value  # r0, in Ω
await device.analog.inputs[0].set_correction(1000)  # one calibration point
```

The factory reset of this family is speed code 8 in `0x00FE`, sent to the module address: it needs no
special unit and reaches only the addressed module. The documented `FF 06 00 FB 00 00` frame also
works, but it resets every module on the bus and is therefore not used. The `reset_unit` parameter
stays in the signature for the families that need it; R4D7G04 ignores it.

Writing the bus address is part of the settings block, but only when the family allows it:
`device.settings.set_address()` raises `UnsupportedOperationError` on 10IOAXX, where switches set the
address, and `ValueOutOfRangeError` for an address outside the family's range.

Reading is split by block on purpose: the `digital` block reads the output mask (two separate
single-register reads on 10IOAXX and R4D7G04, one request on RYR) and, where the family has inputs,
their mask; the `settings` block is one request. `await device.async_update()` reads every block that
exists, and a block that fails does not stop the others: the first error is raised after all of them are
tried, so a slow or unreachable device never hides the state that was read successfully.

Settings writes are verified. Every settings write is followed by a read-back, and a device that
acknowledges a write but keeps another value raises `ValueNotStoredError` instead of pretending success.
A family that adds its own settings has its own block class: `device.settings` of a PTDNC04 is a
`PTDNC04SettingsBlock` with `resolution` and `timeout`, and `isinstance` tells a caller which settings
the family has. A setting is reached by its typed member — there is no write by field name.
The exceptions are the factory reset, after which the device changes speed, parity and address so a
read-back would fail for reasons that are not an error, and RYR channel commands: momentary, interlock
and delay change the relay asynchronously, so the next state poll shows the result. Corrections on
PT21A01, PTDNC04, PTA9B01 and its clone are write-only: when `family.correction_readback` is false,
`channel.set_correction()` sends one frame and does not read it back. Corrections are read on demand by
`device.analog.async_update_corrections()`, not on every poll.

## Supported devices

| Model | Inputs | Relays | Analog inputs | Product ID |
|---|---|---|---|---|
| 10IOA01 | 1 | 1 | — | 1001 |
| 10IOA02 | 2 | 2 | — | 1002 |
| 10IOA04 | 4 | 4 | — | 1004 |
| 10IOA08 | 8 | 8 | — | 1008 |
| 10IOA12 | 12 | 12 | — | 1012 |
| RYR404A | — | 4 | — | — |
| RYR408B | — | 8 | — | — |
| RYR416C | — | 16 | — | — |
| RYR432D (documented, not bench-verified) | — | 32 | — | — |
| R4D7G04 | 2 | 4 | I1 (0–20 mA), V1 (0–10 V), V2 (0–24 V) | — |
| N4VIA02 1 A | — | — | I1/I2 (0–1 A), V1/V2 (0–30 V) | — |
| N4VIA02 2 A | — | — | I1/I2 (0–2 A), V1/V2 (0–30 V) | — |
| N4VIA02 5 A | — | — | I1/I2 (0–5 A), V1/V2 (0–30 V) | — |
| N4AIA08 (live) | — | — | I1–I8 (0–20 mA) | 2508 |
| N4AIB16 (documented) | — | — | I1–I15 (0–20 mA), V1+ (0–30 V) | 2516 |
| N4AIC24 (documented) | — | — | I1–I22 (0–20 mA), V1+/V2+ (0–30 V) | 2524 |
| N43VD04 5 V (documented) | — | — | V1–V4 (0–5 V) | — |
| N43VD04 10 V (live) | — | — | V1–V4 (0–10 V) | — |
| N43VD04 20 V (documented) | — | — | V1–V4 (0–20 V) | — |
| PWM8A04 (live, RS485 only) | — | — | P1–P3 (PWM, 0–20 kHz, 0–100 %) | — |

| Temperature reader | Channels | Values | Corrections |
|---|---|---|---|
| PT21A01 A / B, PT22B01 A / B | 1 × PT100 | temperature, resistance | absolute, write-only |
| PTDNC04 A / B (PT100 or PT1000) | 4 × PT100/PT1000 | temperature, resistance per channel | absolute, write-only |
| PTA9B01 A / B | 1 × PT100 | temperature, resistance | absolute, write-only |
| PTA9B01 clone | 1 × PT100 | temperature, resistance | offset, write-only |

PT21A01 and PT22B01 differ by board and terminals, and each has a profile for the A and B range, so
the family has four profiles. PTDNC04 has two range profiles and no variants: the sensor type does not
change the register map or the decode, so it stays a documentation fact; its settings block is
different from the other readers. The unmarked PTA9B01 clone uses the
same map as the original but treats code 5 as 115200 and its corrections as offsets, so it is a
separate family with a single profile.

N4AIA is measurement-only: no relays, no discrete inputs and no state block. All models share the
`FC04` map, but the profile decides how many channels are read and where the voltage channels sit
(index 15 for B16, 22–23 for C24). Product ID is read from `0x00F7`, so the model is detected instead
of chosen by marking.

N43VD04 is also measurement-only: four voltage inputs, no state block and no digital channels. Its
5/10/20 V version is not visible over the bus, so each range is a profile and the model is chosen by
marking. Measurements are one `FC03` request at `0x0000`; the settings block is `0x00FB–0x00FE`,
without a parity register or `0x00FF`. Address 254 is the tested maximum and applies immediately;
speed and the 40 ms delay steps apply after a power cycle; factory reset is speed code 5 and also
applies after a restart.

PWM8A04 is output-only: three channels, no inputs, no state block and no Product ID. In the table above
its channels sit under analog inputs only because the table has no PWM column; a PWM channel is
neither a relay nor an analog input. The library supports the RS485 builds only; the `_A` and `_B`
suffixes are the
pin headers and the 5 V/12 V builds differ in power, so neither changes the register map and the
family has a single profile. Its settings block is `0x00FB–0x00FF`, including parity, which the device
maps the other way round from the manual: code 1 is even and code 2 is odd. Address 1–247 applies
immediately, speed and parity apply after a power cycle, and the factory reset is a zero written to
`0x00FB` at the module address.

Catalogue articles such as `10IOA0112VR` differ in power supply and enclosure only; the protocol is
the same, so profiles use the base model name. Temperature profiles add the documented range to the
name (`PT21A01 A`), because the range is part of what the profile describes. R4D7G04 has no Product ID
register, so its profile
declares none and a form skips the model step while the family has one model. RYR has no Product ID
either: choose 404A/408B/416C/432D from the board marking. The first three were checked on live
modules; 432D comes from the documentation.

## Dependencies

The lower bound is `modbus-connection>=4.12.4`, which is exactly what the `modbus` integration of
Home Assistant 2026.10.4 pins (`modbus-connection[tmodbus]==4.12.4`). That is also the target Home
Assistant: it is the newest release `pytest-homeassistant-custom-component` supports today, and
raising the target would break the integration's test stack until the plugin catches up. Newer
releases stay compatible — 2026.11.0 pins 4.12.7, 2026.11.3 pins 4.12.8, both inside the range —
while 2026.10.0 pins 4.12.3 and is not supported: installing there would force an upgrade of a
dependency Home Assistant pins exactly (2026.10.1–2026.10.4 pin 4.12.4, so they are fine). CI runs the suite twice: against the floor, read from
`pyproject.toml`, and against the latest release.

## Protocol notes

- Defaults: 9600 baud, 8 data bits, no parity, 1 stop bit. The address range and its writability are
  declared by the family: 10IOAXX uses 1–63 and switches, so `async_write_bus_address()` refuses before
  a frame; RYR uses 1–63 and DIP switches, with the same refusal; R4D7G04 documents 1–248 and applies
  a written address immediately; PT21A01 goes up to 254; N43VD04 takes 1–254, tested up to 254;
  PWM8A04 takes 1–247, tested up to 247; PTDNC04 and PTA9B01 stop at 247.
- Temperature readers: PT21A01 reads `0x0000`/`0x0020` as single registers; PTDNC04 reads four words
  from each of those blocks; PTA9B01 reads `0x0000`–`0x0006` as one block. PTDNC04's `0x00F5` selects
  0,1 °C or 0,01 °C; resistance is always 0,1 Ω. Corrections are absolute except on the clone, where
  they are offsets.
- PTA9B01 has no parity register, no return-time register and no `0x00FB` block; its reset is code 5
  in `0x0003` and needs a power cycle. On the clone code 5 is 115200, so the clone has no software
  reset.
- Outputs are read from the holding register `0x0080` and written as single coils; inputs are read
  from `0x0090`. A short input pulse can fall between two polls — the device does not latch it.
- RYR reads its relay state from `0x0080`, plus `0x0081` on the 32-channel RYR432D; bit N is channel N.
  A single relay is one FC05 coil write, and the whole mask is one FC06 write (one FC16 write of two
  registers on RYR432D). Channel commands go to holding registers `0x0000`–`0x001F`: `0x0100` on,
  `0x0200` off, `0x0300` toggle, `0x0400` interlock, `0x0500` momentary, `0x06XX` on for XX seconds
  (0–255), `0x0700` all on and `0x0800` all off. The global commands are written to the canonical
  channel 0, although the firmware accepts them from any channel.
- RYR commands are not confirmed by a read: momentary, interlock and delay change the relay later.
  The device echoes and silently ignores a channel, mask or delay outside the model, so the library
  checks all three against the profile before sending the frame.
- RYR settings are `0x00FB`–`0x00FF`, read as one five-register request: reset, return time, address,
  speed and parity. The return time counts 40 ms steps up to 25 (1000 ms); parity is 0 none, 1 even,
  2 odd. Address and speed are DIP-switch facts and are read-only in the library; reset writes 0 to
  `0x00FB` on the module address and is not read back. The broadcast `0xFF` reset reaches every module
  on the bus and is not exposed. RYR432D is documented but has not been on the bench, so its 32-bit
  mask is verified by mock tests only.
- 10IOA12 is the 12-channel model: its relays and inputs map to bits 0–11, and bits 12–15 are
  ignored. The 24 V version needs 24 V on `VIN`; at 12 V the channel LEDs light but the relay coils
  do not pull. Address 0 is the Modbus broadcast, not a device address: the module answers to it,
  but the family declares 1–63; the library does not inspect the bound unit, and the integration
  rejects 0 in the wizard. The manual names the address switches `A0`–`A5`; the part is
  numbered 1–6 and the board prints `A1`–`A6`, so `A0` is switch 1 and `A5` is switch 6.
- R4D7G04 reads its three analog words from `0x00A0`–`0x00A2` (I1, V1, V2) and their correction
  coefficients from `0x00C0`–`0x00C2`; the device applies the coefficient before reporting the value.
  The analog and discrete auto-report periods are separate registers (`0x00F6` and `0x00F8`).
- N4VIA02 reads currents from `0x0000`–`0x0001` and voltages from `0x0020`–`0x0021` in two requests: a
  request through the gap is refused with exception 02, and a single read of an odd address returns the
  even neighbour. Current is signed (1 mA per unit), voltage unsigned (0.01 V). Calibration on
  `0x0040`/`0x0041`/`0x0060`/`0x0061` is an absolute value written without read-back; the library
  passes any 16-bit word, and the integration warns that a wrong value spoils the channel. The
  undocumented block `0x00A0`–`0x00A3` is not polled and is readable through `device.service` for
  diagnostics.
- N43VD04 reads four unsigned voltages from `0x0000`–`0x0003` in one `FC03` request and coefficients
  from `0x0070`–`0x0073`; the device applies the coefficient. Settings are only `0x00FB`–`0x00FE`
  (reset, delay, address, speed) — `0x00FF` and parity do not exist on the tested module. Speed and
  the 40 ms delay apply after a power cycle; the address applies immediately. Factory reset is speed
  code 5 and also applies after a restart. Reverse polarity has no sign and can look like a positive
  voltage; the library returns the word as data and does not clamp it to the nominal range.
- PWM8A04 reads frequencies from `0x0000`–`0x0002` and duty cycles from `0x0070`–`0x0072`, two `FC03`
  requests, and writes one setpoint per `FC06`. `FC16` is not used for setpoints: the device applies
  the valid values of a group even when it answers exception 03 for an invalid one, so a group write
  can leave half the block changed. Frequency 0 is legal and holds the channel low. The setpoints are
  lost when the power goes away, and the module starts generating 1000 Hz / 50 % immediately after
  power-up; the family reports `setpoints_volatile`. The delay is 1 ms steps up to 1000 ms: above
  that the device clears the register instead of answering with an error, so the library refuses the
  value before the frame. Parity on this device is 0 none, 1 even, 2 odd — the reverse of its manual,
  and the family declares the tested map.
- N4VIA02 resets on its own address (`0x00FB=0`); the factory defaults (address 1, 9600 8N1, delay 0)
  and the factory calibration apply only after a power cycle, so `async_factory_reset()` does not
  verify the result. The hardware `RES` behaves the same, and re-writing the address and speed before
  the power cycle does not preserve them. The broadcast `0xFF` frame is not needed and is not exposed.
- Parity codes differ between families: 10IOAXX uses 1 for odd and 2 for even, R4D7G04 the opposite,
  and RYR uses 0 none, 1 even, 2 odd. The family declares the mapping, so callers pass
  `Parity.ODD` / `Parity.EVEN`.
- Changing baud rate or parity is stored immediately but takes effect only after a power cycle. RYR
  speed is set by DIP switches and is not writable; its parity still applies after a power cycle.
- The factory reset (`0x00FB`) is available as a method but is not exposed by the integration. On
  R4D7G04 the reset is speed code 8 in `0x00FE` on the module address, so no special unit is needed;
  RYR writes 0 to `0x00FB` on the module address and does not use a broadcast; N43VD04 resets with
  speed code 5, which takes effect after a restart, so it also needs no special unit; PWM8A04 writes 0
  to `0x00FB` on the module address, which takes effect immediately; a family that
  resets by a frame declares `family.reset_unit_id` when the frame targets another address.

Device facts, the register map and the differences between firmware versions are documented in
[the library documentation](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/10ioaxx/DEVICE-FACTS.md)
for 10IOAXX, in
[the RYR facts](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/ryr/DEVICE-FACTS.md),
in
[the R4D7G04 facts](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/r4d7g04/DEVICE-FACTS.md)
and in
[the N4VIA02 facts](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/n4via02/DEVICE-FACTS.md)
and [the N4AIA facts](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/n4aia/DEVICE-FACTS.md)
and [the N43VD04 facts](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/n43vd04/DEVICE-FACTS.md)
and [the PWM8A04 facts](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/pwm8a04/DEVICE-FACTS.md).
The temperature readers are documented in
[PT21A01/PT22B01](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/pt21a01/DEVICE-FACTS.md),
[PTDNC04](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/ptdnc04/DEVICE-FACTS.md)
and [PTA9B01](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/pta9b01/DEVICE-FACTS.md).
The cross-family picture is in
[the family overview](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/FAMILIES.md).

## Development

```bash
python -m pytest --cov=eletechsup_modbus_library
ruff format --check .
ruff check .
mypy src
```

Pytest plugins come from their entry points. If `PYTEST_DISABLE_PLUGIN_AUTOLOAD` is set in the
environment, pass them explicitly: `python -m pytest -p pytest_asyncio.plugin -p pytest_cov.plugin
-p modbus_connection.pytest_plugin`.

The transport is mocked on its boundary with the in-memory backend, so the tests need neither
hardware nor a serial port. The change's `tasks.md` names the requirement behind each test group;
scenarios that only a real device can show — reset behaviour, baud rate taking effect after a power
cycle, the input-to-output link — are marked there as live checks.

## License

MIT — see [LICENSE](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/LICENSE).
