# Changelog

## 0.3.0 - 2026-12-01

The family now says which baud rates it supports, so a caller can offer a choice instead of guessing.

- `DeviceProfile.baudrates` declares the rates a model supports: every standard code by default, and a
  profile with an empty set or a rate outside the code table is rejected.
- `baudrates_for_family()` returns the rates every model of a family supports, for callers that build a
  form before the model is known.
- Writing a rate outside the profile raises `UnsupportedValueError` with the family's set, before any
  frame is sent; a register code outside the set reads as `None` instead of a rate from the global table.
- No dependency changes: the `modbus-connection` floor stays 4.12.3.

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
