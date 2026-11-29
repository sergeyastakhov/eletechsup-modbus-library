# Changelog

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
