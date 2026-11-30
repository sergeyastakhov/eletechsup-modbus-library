"""Registry of the supported models, family by family."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from .const import FAMILY_10IOAXX
from .errors import UnknownFamilyError, UnknownModelError
from .layouts import MaskRegistersLayout
from .profiles import DeviceProfile

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping


def build_registry(profiles: Iterable[DeviceProfile]) -> Mapping[str, DeviceProfile]:
    """Validate profiles and return an immutable model-to-profile registry.

    A registry never accepts two profiles for one model name, and every profile
    is validated when it is created, so an unknown layout or a broken channel
    count cannot reach the device object.
    """
    registry: dict[str, DeviceProfile] = {}
    for profile in profiles:
        if profile.model in registry:
            message = f"duplicate profile for model {profile.model!r}"
            raise ValueError(message)
        registry[profile.model] = profile
    return MappingProxyType(registry)


_BUILTIN_PROFILES: Final[tuple[DeviceProfile, ...]] = tuple(
    DeviceProfile(
        family=FAMILY_10IOAXX,
        model=f"10IOA{channels:02d}",
        name=f"10IOA{channels:02d} {channels}-in / {channels}-out RS485 IO controller",
        layout=MaskRegistersLayout,
        digital_inputs=channels,
        digital_outputs=channels,
        product_ids=(1000 + channels,),
    )
    for channels in (1, 2, 4, 8, 12)
)

PROFILES: Final[Mapping[str, DeviceProfile]] = build_registry(_BUILTIN_PROFILES)


def families(registry: Mapping[str, DeviceProfile] = PROFILES) -> tuple[str, ...]:
    """Return the registered families, sorted."""
    return tuple(sorted({profile.family for profile in registry.values()}))


def profiles_for_family(
    family: str, registry: Mapping[str, DeviceProfile] = PROFILES
) -> tuple[DeviceProfile, ...]:
    """Return every profile of one family, in registration order."""
    found = tuple(profile for profile in registry.values() if profile.family == family)
    if not found:
        raise UnknownFamilyError(family)
    return found


def baudrates_for_family(
    family: str, registry: Mapping[str, DeviceProfile] = PROFILES
) -> tuple[int, ...]:
    """Return the baud rates every model of one family supports, ascending.

    Callers that need the link settings before a model is known (the config flow
    does) cannot ask a profile, so the family answer is the common subset: a rate
    offered here works with any model of the family.
    """
    profiles = profiles_for_family(family, registry)
    common = set(profiles[0].baudrates)
    for profile in profiles[1:]:
        common &= set(profile.baudrates)
    return tuple(sorted(common))


def profile_for_model(
    model: str, registry: Mapping[str, DeviceProfile] = PROFILES
) -> DeviceProfile | None:
    """Return the profile for a base model name, or ``None``."""
    return registry.get(model)


def profile_for_model_in_family(
    family: str, model: str, registry: Mapping[str, DeviceProfile] = PROFILES
) -> DeviceProfile | None:
    """Return the profile when both family and model match."""
    profile = registry.get(model)
    if profile is None or profile.family != family:
        return None
    return profile


def profile_for_product_id(
    family: str, value: int, registry: Mapping[str, DeviceProfile] = PROFILES
) -> DeviceProfile | None:
    """Return the profile whose product ID matches inside one family.

    Numeric product IDs are only unique within a family: 2508 and 2516 are
    used by two different families.
    """
    for profile in registry.values():
        if profile.family == family and value in profile.product_ids:
            return profile
    return None


def require_profile(model: str, registry: Mapping[str, DeviceProfile] = PROFILES) -> DeviceProfile:
    """Return the profile or raise ``UnknownModelError``."""
    profile = profile_for_model(model, registry)
    if profile is None:
        raise UnknownModelError(model)
    return profile


__all__ = [
    "PROFILES",
    "baudrates_for_family",
    "build_registry",
    "families",
    "profile_for_model",
    "profile_for_model_in_family",
    "profile_for_product_id",
    "profiles_for_family",
    "require_profile",
]
