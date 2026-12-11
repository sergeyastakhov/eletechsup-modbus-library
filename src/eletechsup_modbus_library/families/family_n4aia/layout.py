"""Register layout of the N4AIA family: measurement arrays and settings."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from eletechsup_modbus_library.errors import UnsupportedOperationError
from eletechsup_modbus_library.layouts import Layout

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
    from modbus_connection.model import Component

__all__ = ["N4AIALayout"]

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


class N4AIALayout(Layout):
    """A measurement-only map: FC04 channels, coefficients and settings.

    The family has no state block and no digital outputs. Channels are selected
    by the profile's channel count so a model reads only its own registers.
    """

    def state_component(self) -> Component | None:
        """The family has no masks or digital state."""
        return None

    def settings_component(self) -> Component | None:
        """The settings block in its two documented windows."""
        if not self._profile.family.has_service_block:
            return None
        return N4AIASettings(self._unit)

    def analog_component(self) -> Component | None:
        """The input block matching the profile's channel count."""
        count = len(self._profile.analog_inputs)
        component = _ANALOG.get(count)
        if component is None:
            message = f"{self._profile.model}: unsupported analog channel count {count}"
            raise ValueError(message)
        return component(self._unit)

    def corrections_component(self) -> Component | None:
        """The coefficient block matching the profile's channel count."""
        count = len(self._profile.analog_inputs)
        component = _CORRECTIONS.get(count)
        if component is None:
            message = f"{self._profile.model}: unsupported correction channel count {count}"
            raise ValueError(message)
        return component(self._unit)

    async def write_digital_output(self, channel: int, *, on: bool) -> None:  # noqa: ARG002
        """Refuse a single output: the model has no outputs."""
        raise UnsupportedOperationError(self._profile.model, "digital output")

    async def write_digital_outputs_mask(self, mask: int) -> None:  # noqa: ARG002
        """Refuse a mask write: the model has no outputs."""
        raise UnsupportedOperationError(self._profile.model, "digital outputs mask")
