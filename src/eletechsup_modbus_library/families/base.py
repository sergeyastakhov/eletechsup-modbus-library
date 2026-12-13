"""The family contract: what every model of a product line shares."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

from eletechsup_modbus_library.const import (
    BAUDRATES,
    DEFAULT_PARITY_CODES,
    MAX_BAUDRATE_CODE,
    MAX_MODBUS_ADDRESS,
    MAX_REGISTER_VALUE,
    MAX_RETURN_TIME_LIMIT,
    MAX_RETURN_TIME_STEPS,
    MAX_UNIT_ID,
    CorrectionKind,
    ResetStyle,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from modbus_connection import ModbusUnit

    from eletechsup_modbus_library.blocks import Blocks
    from eletechsup_modbus_library.profiles import DeviceProfile

__all__ = ["DeviceFamily"]

#: A family knows how to build its blocks from a unit and a profile.
BuildBlocks = "Callable[[ModbusUnit, DeviceProfile], Blocks]"


@dataclass(frozen=True, slots=True)
class DeviceFamily:
    """Everything the library knows about a family of modules.

    A family is one register map, one set of link parameters and one kind of
    correction; its models differ in channel counts, product IDs and hardware
    variants. The profile of a model points at one of these, so the family facts
    are written once instead of repeated per model.

    ``setpoints_volatile`` states that written setpoints (frequency, duty cycle)
    are lost when the device loses power: the caller has to write them again
    after every reconnect. It describes the device, not the intent of the
    caller, and defaults to ``False`` for families that keep their setpoints.
    """

    key: str
    name: str
    build: Callable[[ModbusUnit, DeviceProfile], Blocks]
    min_address: int
    max_address: int
    baudrates: tuple[int, ...] = tuple(BAUDRATES.values())
    baudrate_codes: Mapping[int, int] | None = None
    parity_codes: Mapping[str, int] = field(
        default_factory=lambda: MappingProxyType(dict(DEFAULT_PARITY_CODES))
    )
    bus_delay_step_ms: int = 1
    max_return_time_steps: int = MAX_RETURN_TIME_STEPS
    address_writable: bool = False
    baudrate_writable: bool = True
    address_applies_immediately: bool = False
    bus_settings_need_power_cycle: bool = True
    has_product_id: bool = True
    #: The family has the answer-delay register; PTA9B01 and its clone do not.
    has_return_time: bool = True
    reset_unit_id: int | None = None
    reset_style: ResetStyle = ResetStyle.FRAME
    reset_code: int | None = None
    correction: CorrectionKind | None = None
    correction_readback: bool = True
    setpoints_volatile: bool = False

    def __post_init__(self) -> None:
        """Reject a family the library cannot serve."""
        _validate_build(self.build, self.key)
        if self.parity_codes and set(self.parity_codes) != {"N", "O", "E"}:
            message = f"{self.key}: parity codes must define N, O and E, or be empty"
            raise ValueError(message)
        if self.bus_delay_step_ms <= 0:
            message = f"{self.key}: return-time step must be positive"
            raise ValueError(message)
        if not 1 <= self.max_return_time_steps <= MAX_RETURN_TIME_LIMIT:
            message = (
                f"{self.key}: return-time limit {self.max_return_time_steps} "
                f"is outside 1..{MAX_RETURN_TIME_LIMIT} steps"
            )
            raise ValueError(message)
        _validate_baudrates(self)
        if not 1 <= self.min_address <= self.max_address <= MAX_MODBUS_ADDRESS:
            message = (
                f"{self.key}: address range {self.min_address}..{self.max_address} "
                f"is outside 1..{MAX_MODBUS_ADDRESS}"
            )
            raise ValueError(message)
        _validate_reset(self)


def _validate_build(build: object, key: str) -> None:
    """Reject a family whose blocks cannot be built at all.

    The check takes ``object`` so it also guards callers that build a family from
    untyped data, such as a configuration file or a test double.
    """
    if not callable(build):
        message = f"{key}: build must be a callable returning Blocks"
        raise ValueError(message)


def _validate_baudrates(family: DeviceFamily) -> None:
    """Reject an empty or inconsistent baud-rate description."""
    if not family.baudrates:
        message = f"{family.key}: at least one baud rate is required"
        raise ValueError(message)
    unknown = sorted(set(family.baudrates) - set(BAUDRATES.values()))
    if unknown:
        message = f"{family.key}: baud rates outside the code table: {unknown}"
        raise ValueError(message)
    if family.baudrate_codes is None:
        return
    if not set(family.baudrate_codes).issubset(set(family.baudrates)):
        message = f"{family.key}: baudrate codes name a rate outside the set"
        raise ValueError(message)
    if any(not 0 <= code <= MAX_BAUDRATE_CODE for code in family.baudrate_codes.values()):
        message = f"{family.key}: baudrate codes must be 0..{MAX_BAUDRATE_CODE}"
        raise ValueError(message)


def _validate_reset(family: DeviceFamily) -> None:
    """Reject a reset description that cannot produce a frame."""
    if family.reset_unit_id is not None and not 0 <= family.reset_unit_id <= MAX_UNIT_ID:
        message = f"{family.key}: reset unit id {family.reset_unit_id} is outside 0..{MAX_UNIT_ID}"
        raise ValueError(message)
    if family.reset_style is ResetStyle.SPEED_CODE:
        if family.reset_code is None or not 0 <= family.reset_code <= MAX_REGISTER_VALUE:
            message = f"{family.key}: a speed-code reset needs a reset code"
            raise ValueError(message)
    elif family.reset_code is not None:
        message = f"{family.key}: a reset code is only valid for a speed-code reset"
        raise ValueError(message)
