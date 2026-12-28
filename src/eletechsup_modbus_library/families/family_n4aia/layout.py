"""Register map of the N4AIA family: measurement arrays and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from eletechsup_modbus_library.blocks import (
    AnalogInputBlock,
    AutoReportSettingsBlock,
    Blocks,
)

from .components import (
    N4AIAAnalog08,
    N4AIAAnalog16,
    N4AIAAnalog24,
    N4AIACorrections08,
    N4AIACorrections16,
    N4AIACorrections24,
    N4AIASettings,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["build"]

_ANALOG: Final = {
    8: N4AIAAnalog08,
    16: N4AIAAnalog16,
    24: N4AIAAnalog24,
}
_CORRECTIONS: Final = {
    8: N4AIACorrections08,
    16: N4AIACorrections16,
    24: N4AIACorrections24,
}


def build(unit: ModbusUnit, profile: DeviceProfile) -> Blocks:
    """Assemble the analog and settings blocks of an N4AIA model.

    Channels are selected by the profile's channel count, so a model reads only
    its own registers.
    """
    count = len(profile.analog_inputs)
    analog = _ANALOG.get(count)
    corrections = _CORRECTIONS.get(count)
    if analog is None or corrections is None:
        message = f"{profile.model}: unsupported analog channel count {count}"
        raise ValueError(message)
    settings = AutoReportSettingsBlock(unit, profile, N4AIASettings(unit))
    return Blocks(
        analog_inputs=AnalogInputBlock(
            unit,
            profile,
            analog(unit),
            corrections(unit),
        ),
        settings=settings,
    )
