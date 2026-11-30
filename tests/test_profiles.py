"""Profiles, registry lookups and the extension contract."""

from __future__ import annotations

from types import MappingProxyType

import pytest

from eletechsup_modbus_library import (
    BAUDRATES,
    PROFILES,
    CorrectionKind,
    DeviceProfile,
    UnknownFamilyError,
    UnknownLayoutError,
    UnknownModelError,
    UnknownVariantError,
    baudrates_for_family,
    build_registry,
    families,
    profile_for_model,
    profile_for_model_in_family,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.layouts import Layout, MaskRegistersLayout
from eletechsup_modbus_library.profiles import AnalogChannel, ensure_variant


class _PendingLayout(Layout):
    """A layout whose family is documented but has no component yet."""

    def state_component(self):
        """Nothing to read yet."""
        return

    def settings_component(self):
        """No settings block yet."""
        return

    async def write_digital_output(self, channel: int, *, on: bool) -> None:
        """Not implemented until the family arrives."""
        raise NotImplementedError

    async def write_digital_outputs_mask(self, mask: int) -> None:
        """Not implemented until the family arrives."""
        raise NotImplementedError


MODELS = ["10IOA01", "10IOA02", "10IOA04", "10IOA08", "10IOA12"]


def test_builtin_registry_holds_five_models() -> None:
    """The family ships five profiles, one per base model."""
    assert sorted(PROFILES) == MODELS
    assert families() == ("10ioaxx",)


@pytest.mark.parametrize(("model", "channels"), [("10IOA01", 1), ("10IOA12", 12)])
def test_profile_counts_match_model_name(model: str, channels: int) -> None:
    """Channel counts follow the model name."""
    profile = require_profile(model)
    assert (profile.digital_inputs, profile.digital_outputs) == (channels, channels)
    assert profile.product_ids == (1000 + channels,)


def test_profiles_use_mask_layout() -> None:
    """Every 10IOAXX profile is read through the two masks."""
    assert {profile.layout for profile in PROFILES.values()} == {MaskRegistersLayout}


def test_unknown_model_is_none_or_raises() -> None:
    """An unknown model is a ``None`` lookup and a typed error otherwise."""
    assert profile_for_model("10IOA99") is None
    with pytest.raises(UnknownModelError):
        require_profile("10IOA99")


def test_model_lookup_is_scoped_by_family() -> None:
    """A model of another family does not resolve."""
    assert profile_for_model_in_family("10ioaxx", "10IOA08") is require_profile("10IOA08")
    assert profile_for_model_in_family("ryr", "10IOA08") is None


def test_product_id_lookup_is_scoped_by_family() -> None:
    """Lookups return the profile only inside the requested family."""
    assert profile_for_product_id("10ioaxx", 1008) is require_profile("10IOA08")
    assert profile_for_product_id("25io", 1008) is None


def test_product_id_collision_between_families() -> None:
    """The same numeric product ID in two families stays inside its family."""
    registry = build_registry(
        [
            DeviceProfile(
                family="25io",
                model="25IOA08",
                name="25IOA08",
                layout=MaskRegistersLayout,
                digital_inputs=8,
                digital_outputs=8,
                product_ids=(2508,),
            ),
            DeviceProfile(
                family="n4aia",
                model="N4AIA08",
                name="N4AIA08",
                layout=_PendingLayout,
                digital_inputs=0,
                digital_outputs=0,
                product_ids=(2508,),
            ),
        ]
    )
    assert profile_for_product_id("25io", 2508, registry).model == "25IOA08"
    assert profile_for_product_id("n4aia", 2508, registry).model == "N4AIA08"


def test_profiles_for_family_raises_for_unknown_family() -> None:
    """Asking for an unregistered family is a typed error."""
    with pytest.raises(UnknownFamilyError):
        profiles_for_family("no-such-family")


def test_unknown_layout_is_rejected() -> None:
    """A layout the library cannot read never enters the registry."""
    with pytest.raises(UnknownLayoutError):
        DeviceProfile(
            family="x",
            model="X1",
            name="X1",
            layout="mystery",  # type: ignore[arg-type]
            digital_inputs=1,
            digital_outputs=1,
            product_ids=(1,),
        )


def test_duplicate_model_is_rejected() -> None:
    """Two profiles for one model name are a programming error."""
    profile = DeviceProfile(
        family="x",
        model="X1",
        name="X1",
        layout=MaskRegistersLayout,
        digital_inputs=1,
        digital_outputs=1,
        product_ids=(1,),
    )
    with pytest.raises(ValueError, match="duplicate"):
        build_registry([profile, profile])


@pytest.mark.parametrize(
    "kwargs",
    [
        {"digital_inputs": -1},
        {"digital_outputs": -1},
        {"bus_delay_step_ms": 0},
        {"parity_codes": MappingProxyType({"N": 0})},
        {"product_ids": ()},
    ],
)
def test_invalid_profiles_are_rejected(kwargs: dict[str, object]) -> None:
    """Profiles that make no sense are rejected at construction."""
    base: dict[str, object] = {
        "family": "x",
        "model": "X1",
        "name": "X1",
        "layout": MaskRegistersLayout,
        "digital_inputs": 1,
        "digital_outputs": 1,
        "product_ids": (1,),
    }
    with pytest.raises(
        ValueError,
        match=r"cannot be negative|must be positive|must define|required",
    ):
        DeviceProfile(**{**base, **kwargs})  # type: ignore[arg-type]


def test_variant_is_required_and_validated() -> None:
    """A family with variants needs an explicit, known one."""
    profile = DeviceProfile(
        family="25io",
        model="25IOA08",
        name="25IOA08",
        layout=MaskRegistersLayout,
        digital_inputs=8,
        digital_outputs=8,
        product_ids=(2508,),
        variants=("m0_open", "m0_shorted"),
    )
    assert ensure_variant(profile, "m0_open") == "m0_open"
    with pytest.raises(UnknownVariantError):
        ensure_variant(profile, None)
    with pytest.raises(UnknownVariantError):
        ensure_variant(profile, "m0_unknown")


def test_variant_for_family_without_variants_is_rejected() -> None:
    """Passing a variant to a family without variants is an error, not a silent ignore."""
    with pytest.raises(UnknownVariantError):
        ensure_variant(require_profile("10IOA08"), "m0_open")
    assert ensure_variant(require_profile("10IOA08"), None) is None


@pytest.mark.parametrize("article", ["10IOA0112VR", "10IOA0124V", "10IOA0412V-C"])
def test_catalogue_articles_are_not_profiles(article: str) -> None:
    """A catalogue article differs in hardware only, so it has no profile of its own."""
    assert profile_for_model(article) is None


def test_unknown_product_id_is_none() -> None:
    """A product ID the registry does not know is not guessed."""
    assert profile_for_product_id("10ioaxx", 9999) is None


def test_analog_channel_decodes_signed_and_scaled_values() -> None:
    """A channel knows its unit, scale and sign."""
    temperature = AnalogChannel(quantity="temperature", unit="°C", scale=0.1, signed=True)
    current = AnalogChannel(quantity="current", unit="mA", scale=1.0, signed=True)
    assert temperature.decode(219) == pytest.approx(21.9)
    assert temperature.decode(0xFF90) == pytest.approx(-11.2)
    assert current.decode(0xFF90) == -112


def test_profile_declares_correction_kind() -> None:
    """A coefficient correction and an absolute one are different kinds."""
    coefficient = DeviceProfile(
        family="ryr",
        model="RYR408B",
        name="RYR408B",
        layout=_PendingLayout,
        digital_inputs=0,
        digital_outputs=8,
        product_ids=(0,),
        correction=CorrectionKind.COEFFICIENT,
    )
    absolute = DeviceProfile(
        family="ptdnc04",
        model="PTDNC04",
        name="PTDNC04",
        layout=_PendingLayout,
        digital_inputs=0,
        digital_outputs=0,
        product_ids=(0,),
        correction=CorrectionKind.ABSOLUTE,
        analog_inputs=(AnalogChannel("temperature", "°C", 0.1, signed=True),),
    )
    assert coefficient.correction is CorrectionKind.COEFFICIENT
    assert absolute.correction is CorrectionKind.ABSOLUTE
    assert absolute.analog_inputs[0].unit == "°C"


def test_foreign_profile_does_not_change_builtin_reading() -> None:
    """A registry with other families leaves 10IOAXX lookups untouched."""
    registry = build_registry(
        [
            *PROFILES.values(),
            DeviceProfile(
                family="n4aia",
                model="N4AIA08",
                name="N4AIA08",
                layout=_PendingLayout,
                digital_inputs=0,
                digital_outputs=0,
                product_ids=(2508,),
                has_service_block=False,
            ),
        ]
    )
    assert profile_for_model("10IOA08", registry) is require_profile("10IOA08")
    assert profile_for_model("N4AIA08", registry).has_service_block is False


def test_layout_must_be_a_layout_subclass() -> None:
    """A profile cannot point at a class the library does not know how to read."""
    base = {
        "family": "x",
        "model": "X1",
        "name": "X1",
        "digital_inputs": 1,
        "digital_outputs": 1,
        "product_ids": (1,),
    }
    with pytest.raises(UnknownLayoutError):
        DeviceProfile(**{**base, "layout": str})  # type: ignore[arg-type]
    with pytest.raises(UnknownLayoutError):
        DeviceProfile(**{**base, "layout": "mask_registers"})  # type: ignore[arg-type]


def test_mask_layout_builds_the_mask_components(mock_modbus_unit) -> None:
    """The layout, not the device, decides which components exist."""
    layout = MaskRegistersLayout(mock_modbus_unit, require_profile("10IOA04"))
    assert layout.state_component().__class__.__name__ == "State"
    assert layout.settings_component().__class__.__name__ == "Settings"


def test_mask_layout_skips_the_settings_block(mock_modbus_unit) -> None:
    """A profile without the service block gets no settings component."""
    profile = DeviceProfile(
        family="x",
        model="X1",
        name="X1",
        layout=MaskRegistersLayout,
        digital_inputs=1,
        digital_outputs=1,
        product_ids=(1,),
        has_service_block=False,
    )
    layout = MaskRegistersLayout(mock_modbus_unit, profile)
    assert layout.settings_component() is None


def test_a_profile_supports_every_standard_rate_by_default() -> None:
    """A profile that says nothing accepts the whole code table."""
    assert require_profile("10IOA04").baudrates == tuple(BAUDRATES.values())


def test_the_family_set_is_the_common_set_of_its_models() -> None:
    """All models of 10IOAXX share the standard table, so that is the family set."""
    assert baudrates_for_family("10ioaxx") == tuple(sorted(BAUDRATES.values()))


def test_a_narrower_model_narrows_the_family_set() -> None:
    """A caller that has no model yet gets only the rates every model supports."""
    base = {
        "family": "n43vd04",
        "layout": _PendingLayout,
        "digital_inputs": 0,
        "digital_outputs": 0,
    }
    registry = build_registry(
        [
            DeviceProfile(
                **base,
                model="N43VD04",
                name="N43VD04",
                product_ids=(4304,),
                baudrates=(1200, 2400, 4800, 9600, 19200),
            ),
            DeviceProfile(
                **base,
                model="N43VD08",
                name="N43VD08",
                product_ids=(4308,),
                baudrates=(1200, 9600, 19200),
            ),
        ]
    )

    assert baudrates_for_family("n43vd04", registry) == (1200, 9600, 19200)


def test_baudrates_for_unknown_family_raises() -> None:
    """Asking for a family the registry does not know is an error, not an empty set."""
    with pytest.raises(UnknownFamilyError):
        baudrates_for_family("nope")


@pytest.mark.parametrize(
    "baudrates",
    [
        pytest.param((), id="empty"),
        pytest.param((9600, 9601), id="not-in-the-code-table"),
    ],
)
def test_a_profile_with_an_impossible_rate_set_is_rejected(baudrates: tuple[int, ...]) -> None:
    """A rate the protocol does not have would be offered to the user and then fail."""
    with pytest.raises(ValueError, match="baud rate"):
        DeviceProfile(
            family="test",
            model="TEST01",
            name="TEST01",
            layout=_PendingLayout,
            digital_inputs=0,
            digital_outputs=0,
            product_ids=(1,),
            baudrates=baudrates,
        )
