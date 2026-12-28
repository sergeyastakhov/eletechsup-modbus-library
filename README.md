# eletechsup-modbus-library

Async Modbus RTU (RS485) protocol library for Eletechsup modules. The library knows the register
maps, value decoding, validation and write rules of the supported families; the transport belongs to
the caller, and nothing here imports Home Assistant.

## What you get

- **Thirteen device families** behind one typed API: discrete inputs and relays, analog and
  temperature measurements, PWM outputs and writable analog voltage outputs.
- **One description per family, one profile per model.** The register map, link parameters,
  correction kind and service window live in a `DeviceFamily`; a `DeviceProfile` adds channel counts,
  Product IDs and channel specifications. Every measurement range is its own profile
  (`N4VIA02 2 A`, `N43VD04 10 V`), so limits live on the channel instead of a variant mechanism.
- **Typed blocks and channels.** `digital`, `analog_inputs`, `pwm_outputs`, `analog_outputs`,
  `settings` and `service` exist only when the family has them; a missing block is `None`, not a
  stub. Channels expose their value and typed setters, and settings are reached by typed members
  rather than by field names.
- **Numeric settings as data.** `SettingSpec` describes each writable numeric setting with its name,
  address, physical and register bounds, step and unit; `SettingsBlock.writable_fields()` lists the
  ones a family actually has, in register order.
- **Writes are checked.** Settings writes are confirmed by reading them back, and a device that keeps
  another value raises `ValueNotStoredError`. Corrections that are write-only are marked as such by
  the family. Raw register dumps for diagnostics are read without touching the cached values.
- **Device quirks are part of the library.** The 10IOAXX firmware variants and the 25IO command sets
  are detected over the bus, auto-report periods, reset styles and volatile PWM setpoints are
  described by the family, and an optional inter-frame pause (`message_spacing_ms`) is passed to the
  transport for modules that need it.
- **Transport-agnostic and async.** The object runs on any `ModbusUnit` from `modbus-connection` — a
  serial port, a TCP gateway or the Home Assistant `modbus` integration. The library never opens or
  closes a connection. It ships `py.typed` and is checked with strict mypy.

## Supported families

Each family is shown with a small photograph; the detailed register maps, protocol notes and
live-verification status are in the [documentation](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/README.md).

### Discrete I/O and relays

| Photo | Family | What it is |
|---|---|---|
| [![10IOAXX modules](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/10ioaxx.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/10ioaxx/images/family-10ioaxx.webp) | **10IOAXX** | 1, 2, 4, 8 or 12 opto-isolated inputs with the same number of relays. Output and input masks, input-to-output relation modes, auto-report and link settings. Two firmware variants are supported and distinguished from the answer-delay register. |
| [![25IO modules](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/25io.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/25io/images/family-25io.webp) | **25IO** | 8, 16 or 32 inputs with the same number of field-effect outputs. Two command sets selected by the M0 jumper — Default (M0 open) and M0 Shorted (M0 closed) — are detected over the bus. Auto-report, relation modes, answer delay and link settings. |
| [![RYR relay modules](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/ryr.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/ryr/images/ryr-family.png) | **RYR** | 4, 8, 16 or 32 relays without inputs. State mask, coil writes and per-channel commands: on/off, toggle, interlock, momentary, delayed switching and all-on/all-off. |
| [![R4D7G04 module](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/r4d7g04.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/r4d7g04/images/R4D7G04.webp) | **R4D7G04** | 4 relays, 2 discrete inputs and 3 analog inputs (0–20 mA, 0–10 V and 0–24 V). Separate auto-report periods, correction coefficients and a writable bus address. |

### Measurements

| Photo | Family | What it is |
|---|---|---|
| [![N4AIA modules](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/n4aia.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/n4aia/images/n4aia-family.webp) | **N4AIA** | 8, 16 or 24 analog inputs for current and voltage; the model is identified by Product ID, and correction coefficients are applied by the device. |
| [![N4VIA02 module](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/n4via02.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/n4via02/images/n4via02-board-front.png) | **N4VIA02** | Two voltage and current measurement channels in 1 A, 2 A and 5 A current ranges; signed current and absolute calibration. |
| [![N43VD04 module](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/n43vd04.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/n43vd04/images/n43vd04-board.png) | **N43VD04** | Four voltage inputs in 5 V, 10 V and 20 V ranges; correction coefficients are applied by the device. |

### Temperature

| Photo | Family | What it is |
|---|---|---|
| [![PT21A01 and PT22B01 modules](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/pt21a01.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/pt21a01/images/PT21A01-PT22B01.webp) | **PT21A01 / PT22B01** | Single-channel PT100 temperature readers exposing temperature and resistance, with absolute corrections. |
| [![PTDNC04 module](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/ptdnc04.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/ptdnc04/images/PTDNC04.webp) | **PTDNC04** | Four-channel PT100/PT1000 reader with temperature and resistance per channel, selectable 0.1 °C or 0.01 °C resolution, timeout and absolute corrections. |
| [![PTA9B01 module](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/pta9b01.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/pta9b01/images/PTA9B01.webp) | **PTA9B01** | Single-channel PT100 reader on the compact early register map; absolute corrections, no parity or answer-delay register, reset through the speed register. |
| [![PTA9B01 clone modules](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/pta9b01-clone.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/pta9b01/images/PTA9B01-clone.webp) | **PTA9B01 clone** | The unmarked clone of PTA9B01: same register map, speed code 5 means 115200, offset corrections and no software reset. |

### PWM outputs

| Photo | Family | What it is |
|---|---|---|
| [![PWM8A04 modules](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/images/pwm8a04.webp)](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/pwm8a04/images/pwm8a04-variants.png) | **PWM8A04** | Three PWM outputs, each with its own frequency (up to 20 kHz) and duty cycle (up to 100 %). Setpoints do not survive a power cycle; RS485 builds are supported. |

### Analog voltage outputs

| Photo | Family | What it is |
|---|---|---|
| ![N4DAC02 module](https://raw.githubusercontent.com/sergeyastakhov/eletechsup-modbus-library/main/docs/n4dac02/images/n4dac02-board.webp) | **N4DAC02** | Two voltage outputs, 0.05–5.40 V on O1 and 0.10–10.25 V on O2, with a channel scale of 0.01 V. Setpoints and output coefficients are writable and survive power cycles. The library returns the stored setpoint and coefficient; it does not measure the output voltage. |

## Installation

```bash
pip install eletechsup-modbus-library
```

Python 3.14 or newer is required. The package depends on `modbus-connection>=4.12.4,<5`; the lower
bound is the version pinned by the `modbus` integration of Home Assistant 2026.10.4, and later 4.x
releases stay compatible. CI runs the suite against both the lower bound and the latest release.

## Usage

The caller owns the `unit` — a serial port, a TCP gateway or the Home Assistant `modbus`
integration. The library never opens or closes a connection.

```python
from eletechsup_modbus_library import EletechsupDevice, require_profile

device = EletechsupDevice(unit, require_profile("10IOA04"))
await device.async_update()

relay = device.digital.outputs[0]
await relay.set(True)
```

`await device.async_update()` reads every block the family has. Analog channels expose their value
in physical units, PWM channels expose frequency and duty cycle, and settings such as the relation
mode, auto-report period or link parameters are written through typed methods and verified by a
read-back.

### Analog voltage outputs

```python
from eletechsup_modbus_library import EletechsupDevice, require_profile

device = EletechsupDevice(unit, require_profile("N4DAC02"))
await device.async_update()

output = device.analog_outputs.outputs[0]
await output.set_voltage(5.0)
print(output.value)  # 5.0: the stored setpoint, not a measured voltage

await device.analog_outputs.async_update_coefficients()
print(output.coefficient)
```

The accepted setpoint ranges are 0.05–5.40 V on CH1 and 0.10–10.25 V on CH2 with a 0.01 V scale;
the documented nominal ranges are 0.05–5.00 V and 0.10–10.00 V. `.value` is always the stored
setpoint in volts, never a measured output. The output coefficient is a separate raw word read on
demand by `async_update_coefficients()`; changing it does not change `.value`. The actual output
voltage, load regulation and startup transients depend on the supply and load and are not measured
by the library.

## Documentation

- [Device documentation](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/README.md) — how the documentation is organised.
- [Architecture and public API](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/ARCHITECTURE.md) — data model, class diagrams and the public Python API.
- [Family overview](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/docs/FAMILIES.md) — what the families share and how they differ.
- [Changelog](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/CHANGELOG.md) — release notes.

## Development

```bash
python -m pytest --cov=eletechsup_modbus_library
ruff format --check .
ruff check .
mypy src
```

Tests use the in-memory Modbus backend, so they need neither hardware nor a serial port. Pytest
plugins are discovered through their entry points; with `PYTEST_DISABLE_PLUGIN_AUTOLOAD` set, pass
them explicitly: `-p pytest_asyncio.plugin -p pytest_cov.plugin -p modbus_connection.pytest_plugin`.

## License

MIT — see [LICENSE](https://github.com/sergeyastakhov/eletechsup-modbus-library/blob/main/LICENSE).
