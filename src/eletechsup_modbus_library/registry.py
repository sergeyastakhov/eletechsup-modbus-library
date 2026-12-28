"""Registry of the supported models, family by family."""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from .errors import UnknownFamilyError, UnknownModelError
from .families.family_10ioaxx import PROFILES as PROFILES_10IOAXX
from .families.family_25io import PROFILES as PROFILES_25IO
from .families.family_n4aia import PROFILES as PROFILES_N4AIA
from .families.family_n4dac02 import PROFILES as PROFILES_N4DAC02
from .families.family_n4via02 import PROFILES as PROFILES_N4VIA02
from .families.family_n43vd04 import PROFILES as PROFILES_N43VD04
from .families.family_pt21a01 import PROFILES as PROFILES_PT21A01
from .families.family_pta9b01 import PROFILES as PROFILES_PTA9B01
from .families.family_pta9b01_clone import PROFILES as PROFILES_PTA9B01_CLONE
from .families.family_ptdnc04 import PROFILES as PROFILES_PTDNC04
from .families.family_pwm8a04 import PROFILES as PROFILES_PWM8A04
from .families.family_r4d7g04 import PROFILES as PROFILES_R4D7G04
from .families.family_ryr import PROFILES as PROFILES_RYR

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from .families import DeviceFamily
    from .profiles import DeviceProfile


def build_registry(profiles: Iterable[DeviceProfile]) -> Mapping[str, DeviceProfile]:
    """Validate profiles and return an immutable model-to-profile registry.

    A registry never accepts two profiles for one model name, and every profile is
    validated when it is created, so an unknown layout or a broken channel count
    cannot reach the device object. One family key also has exactly one
    description: otherwise the family lookup would answer with either of them.
    """
    registry: dict[str, DeviceProfile] = {}
    descriptions: dict[str, DeviceFamily] = {}
    for profile in profiles:
        if profile.model in registry:
            message = f"duplicate profile for model {profile.model!r}"
            raise ValueError(message)
        known = descriptions.setdefault(profile.family.key, profile.family)
        if known is not profile.family:
            message = f"two descriptions for family {profile.family.key!r}"
            raise ValueError(message)
        registry[profile.model] = profile
    return MappingProxyType(registry)


_BUILTIN_PROFILES: Final[tuple[DeviceProfile, ...]] = (
    *PROFILES_25IO,
    *PROFILES_10IOAXX,
    *PROFILES_R4D7G04,
    *PROFILES_N4AIA,
    *PROFILES_N4DAC02,
    *PROFILES_N4VIA02,
    *PROFILES_N43VD04,
    *PROFILES_PWM8A04,
    *PROFILES_PT21A01,
    *PROFILES_PTDNC04,
    *PROFILES_PTA9B01,
    *PROFILES_PTA9B01_CLONE,
    *PROFILES_RYR,
)

PROFILES: Final[Mapping[str, DeviceProfile]] = build_registry(_BUILTIN_PROFILES)


def families(registry: Mapping[str, DeviceProfile] = PROFILES) -> tuple[str, ...]:
    """Return the registered family keys, sorted."""
    return tuple(sorted({profile.family.key for profile in registry.values()}))


def family_for(key: str, registry: Mapping[str, DeviceProfile] = PROFILES) -> DeviceFamily:
    """Return the description of one family, or raise ``UnknownFamilyError``.

    The lookup does not need a model: a caller builds a form from the family
    before it has read the device.
    """
    for profile in registry.values():
        if profile.family.key == key:
            return profile.family
    raise UnknownFamilyError(key)


def profiles_for_family(
    family: str, registry: Mapping[str, DeviceProfile] = PROFILES
) -> tuple[DeviceProfile, ...]:
    """Return every profile of one family, in registration order."""
    found = tuple(profile for profile in registry.values() if profile.family.key == family)
    if not found:
        raise UnknownFamilyError(family)
    return found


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
    if profile is None or profile.family.key != family:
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
        if profile.family.key == family and value in profile.product_ids:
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
    "build_registry",
    "families",
    "family_for",
    "profile_for_model",
    "profile_for_model_in_family",
    "profile_for_product_id",
    "profiles_for_family",
    "require_profile",
]
