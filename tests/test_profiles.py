"""Families, profiles, registry lookups and the extension contract."""

from __future__ import annotations

from types import MappingProxyType

import pytest
from support import synthetic_family, synthetic_profile

from eletechsup_modbus_library import (
    BAUDRATES,
    FAMILY_R4D7G04,
    PROFILES,
    CorrectionKind,
    IOAXXLayout,
    UnknownFamilyError,
    UnknownLayoutError,
    UnknownModelError,
    UnknownVariantError,
    build_registry,
    families,
    family_for,
    profile_for_model,
    profile_for_model_in_family,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_r4d7g04 import R4D7G04Layout
from eletechsup_modbus_library.families.family_ryr import RYRLayout
from eletechsup_modbus_library.layouts import Layout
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


MODELS = [
    "10IOA01",
    "10IOA02",
    "10IOA04",
    "10IOA08",
    "10IOA12",
    "N43VD04 10 V",
    "N43VD04 20 V",
    "N43VD04 5 V",
    "N4AIA08",
    "N4AIB16",
    "N4AIC24",
    "N4VIA02 1 A",
    "N4VIA02 2 A",
    "N4VIA02 5 A",
    "PT21A01 A",
    "PT21A01 B",
    "PT22B01 A",
    "PT22B01 B",
    "PTA9B01 A",
    "PTA9B01 B",
    "PTA9B01 clone",
    "PTDNC04 A",
    "PTDNC04 B",
    "R4D7G04",
    "RYR404A",
    "RYR408B",
    "RYR416C",
    "RYR432D",
]


def test_builtin_registry_holds_all_families() -> None:
    """The library ships every supported model and family."""
    assert sorted(PROFILES) == MODELS
    assert families() == (
        "10ioaxx",
        "n43vd04",
        "n4aia",
        "n4via02",
        "pt21a01",
        "pta9b01",
        "pta9b01_clone",
        "ptdnc04",
        "r4d7g04",
        "ryr",
    )


@pytest.mark.parametrize(("model", "channels"), [("10IOA01", 1), ("10IOA12", 12)])
def test_profile_counts_match_model_name(model: str, channels: int) -> None:
    """Channel counts follow the model name."""
    profile = require_profile(model)
    assert (profile.digital_inputs, profile.digital_outputs) == (channels, channels)
    assert profile.product_ids == (1000 + channels,)


def test_profiles_use_their_family_layout() -> None:
    """Every profile is read through the mask layout of its own family."""
    ten = [profile for profile in PROFILES.values() if profile.family.key == "10ioaxx"]
    r4d7 = [profile for profile in PROFILES.values() if profile.family.key == "r4d7g04"]
    ryr = [profile for profile in PROFILES.values() if profile.family.key == "ryr"]
    assert {profile.family.layout for profile in ten} == {IOAXXLayout}
    assert {profile.family.layout for profile in r4d7} == {R4D7G04Layout}
    assert {profile.family.layout for profile in ryr} == {RYRLayout}
    assert {profile.family.key for profile in ten} == {"10ioaxx"}
    assert {profile.family.key for profile in r4d7} == {"r4d7g04"}
    assert {profile.family.key for profile in ryr} == {"ryr"}


def test_family_lookup_works_before_a_model() -> None:
    """A caller building a form gets the family without reading a device."""
    family = family_for("10ioaxx")

    assert family is PROFILES["10IOA04"].family
    assert family.baudrates == tuple(sorted(BAUDRATES.values()))
    assert (family.min_address, family.max_address) == (1, 63)
    assert family.has_service_block is True


def test_family_for_unknown_key_raises() -> None:
    """Asking for a family the registry does not know is a typed error."""
    with pytest.raises(UnknownFamilyError):
        family_for("nope")


def test_the_switch_family_address_starts_at_one() -> None:
    """The family declares 1..63; binding a unit to 0 is the caller's responsibility."""
    family = family_for("10ioaxx")

    assert (family.min_address, family.max_address) == (1, 63)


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
            synthetic_profile(
                family=synthetic_family(key="25io"),
                model="25IOA08",
                product_ids=(2508,),
            ),
            synthetic_profile(
                family=synthetic_family(key="n4aia", layout=_PendingLayout),
                model="N4AIA08",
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


def test_two_models_share_their_family_description() -> None:
    """Models of one family point at one description, not at one per model."""
    family = synthetic_family(key="25io")
    registry = build_registry(
        [
            synthetic_profile(family=family, model="25IOA08"),
            synthetic_profile(
                family=family, model="25IOB16", digital_inputs=16, digital_outputs=16
            ),
        ]
    )

    assert family_for("25io", registry) is family
    assert all(profile.family is family for profile in profiles_for_family("25io", registry))


def test_two_descriptions_of_one_key_are_rejected() -> None:
    """A family key with two descriptions would make the lookup ambiguous."""
    with pytest.raises(ValueError, match="two descriptions"):
        build_registry(
            [
                synthetic_profile(family=synthetic_family(key="25io")),
                synthetic_profile(family=synthetic_family(key="25io"), model="SYNTH02"),
            ]
        )


def test_duplicate_model_is_rejected() -> None:
    """Two profiles for one model name are a programming error."""
    profile = synthetic_profile()
    with pytest.raises(ValueError, match="duplicate"):
        build_registry([profile, profile])


def test_a_profile_without_a_family_is_rejected() -> None:
    """A profile must point at a family description, not at a bare string."""
    with pytest.raises(ValueError, match="DeviceFamily"):
        synthetic_profile(family="x")


def test_a_profile_cannot_declare_family_properties() -> None:
    """A family fact has one home; a profile cannot carry its own copy."""
    with pytest.raises(TypeError, match="layout"):
        synthetic_profile(layout=IOAXXLayout)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"digital_inputs": -1},
        {"digital_outputs": -1},
        {"product_ids": ()},
    ],
)
def test_invalid_profiles_are_rejected(kwargs: dict[str, object]) -> None:
    """A profile that makes no sense is rejected at construction."""
    with pytest.raises(ValueError, match=r"cannot be negative|required"):
        synthetic_profile(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        pytest.param({"layout": str}, id="layout-not-a-class"),
        pytest.param({"layout": "mask_registers"}, id="layout-as-a-string"),
        pytest.param({"bus_delay_step_ms": 0}, id="zero-delay-step"),
        pytest.param({"max_return_time_steps": 0}, id="zero-delay-limit"),
        pytest.param({"max_return_time_steps": 65536}, id="delay-limit-above-the-word"),
        pytest.param({"bus_delay_step_ms": -5}, id="negative-delay-step"),
        pytest.param({"parity_codes": MappingProxyType({"N": 0})}, id="incomplete-parity-map"),
        pytest.param({"baudrates": ()}, id="empty-rate-set"),
        pytest.param({"baudrates": (9600, 9601)}, id="rate-not-in-the-code-table"),
        pytest.param({"min_address": 0}, id="address-below-one"),
        pytest.param({"max_address": 255}, id="address-above-the-documented-byte"),
        pytest.param({"reset_unit_id": 256}, id="reset-unit-above-the-byte"),
        pytest.param({"min_address": 20, "max_address": 10}, id="reversed-range"),
    ],
)
def test_invalid_families_are_rejected(kwargs: dict[str, object]) -> None:
    """A family the library cannot serve is rejected at construction."""
    match = (
        r"is not a Layout subclass|must define|must be positive"
        r"|return-time limit|baud rate|address range|reset unit"
    )
    with pytest.raises((ValueError, UnknownLayoutError), match=match):
        synthetic_family(**kwargs)


def test_variant_is_required_and_validated() -> None:
    """A family with variants needs an explicit, known one."""
    profile = synthetic_profile(
        family=synthetic_family(key="25io"), model="25IOA08", variants=("m0_open", "m0_shorted")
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


def test_temperature_profiles_cover_each_range() -> None:
    """Every documented range is a profile of its own, with the range in the name."""
    assert [profile.model for profile in profiles_for_family("pt21a01")] == [
        "PT21A01 A",
        "PT21A01 B",
        "PT22B01 A",
        "PT22B01 B",
    ]
    assert [profile.model for profile in profiles_for_family("pta9b01")] == [
        "PTA9B01 A",
        "PTA9B01 B",
    ]
    assert [profile.model for profile in profiles_for_family("ptdnc04")] == [
        "PTDNC04 A",
        "PTDNC04 B",
    ]
    assert [profile.model for profile in profiles_for_family("pta9b01_clone")] == ["PTA9B01 clone"]


def test_temperature_limits_live_on_the_channel() -> None:
    """The nominal range is a channel fact, not a table keyed by a variant."""
    pt21: AnalogChannel = require_profile("PT21A01 B").analog_inputs[0]
    assert (pt21.minimum, pt21.maximum) == (-40.0, 500.0)
    assert require_profile("PT21A01 A").analog_inputs[0].maximum == 220.0
    assert require_profile("PTA9B01 A").analog_inputs[0].minimum == -20.0
    assert require_profile("PTDNC04 B").analog_inputs[0].maximum == 500.0

    resistance = require_profile("PT21A01 A").analog_inputs[1]
    assert resistance.minimum is None
    assert resistance.maximum is None


def test_terminals_follow_the_board_markings() -> None:
    """A terminal is named after the board, and channels are numbered from one."""
    assert [channel.terminal for channel in require_profile("PT21A01 A").analog_inputs] == [
        "P",
        "P",
    ]
    assert [channel.terminal for channel in require_profile("PTA9B01 B").analog_inputs] == [
        "P",
        "P",
    ]
    assert [channel.terminal for channel in require_profile("PTA9B01 clone").analog_inputs] == [
        "P",
        "P",
    ]
    assert [channel.terminal for channel in require_profile("PTDNC04 A").analog_inputs] == [
        "P1",
        "P1",
        "P2",
        "P2",
        "P3",
        "P3",
        "P4",
        "P4",
    ]


def test_the_old_range_and_sensor_type_api_is_gone() -> None:
    """The profile no longer carries a range table or a sensor type list."""
    profile = require_profile("PT21A01 A")
    assert not hasattr(profile, "temperature_range")
    assert not hasattr(profile, "temperature_ranges")
    assert not hasattr(profile, "sensor_types")


def test_sensor_type_is_an_ordinary_variant() -> None:
    """PTDNC04 selects PT100 or PT1000 through the one variant mechanism."""
    profile = require_profile("PTDNC04 A")
    assert profile.variants == ("PT100", "PT1000")
    assert ensure_variant(profile, "PT1000") == "PT1000"
    with pytest.raises(UnknownVariantError):
        ensure_variant(profile, None)
    with pytest.raises(UnknownVariantError):
        ensure_variant(profile, "PT500")

    assert require_profile("PT21A01 A").variants == ()


@pytest.mark.parametrize(
    "channel",
    [
        pytest.param(
            AnalogChannel(
                key="t",
                terminal="CH0",
                quantity="temperature",
                unit="°C",
                minimum=220.0,
                maximum=-40.0,
            ),
            id="reversed",
        ),
        pytest.param(
            AnalogChannel(
                key="t",
                terminal="CH0",
                quantity="temperature",
                unit="°C",
                minimum=10.0,
                maximum=10.0,
            ),
            id="empty",
        ),
    ],
)
def test_channel_limits_without_width_are_rejected(channel: AnalogChannel) -> None:
    """A channel whose limits cannot be satisfied is rejected at construction."""
    with pytest.raises(ValueError, match="have no width"):
        synthetic_profile(analog_inputs=(channel,))


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        pytest.param({"variants": ("A", "A")}, "duplicate variant", id="duplicate-variant"),
        pytest.param({"variants": ("",)}, "must not be empty", id="empty-variant"),
    ],
)
def test_invalid_variant_metadata_is_rejected(kwargs: dict[str, object], match: str) -> None:
    """Profile metadata that cannot be served is rejected at construction."""
    with pytest.raises(ValueError, match=match):
        synthetic_profile(**kwargs)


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


def test_family_declares_correction_kind() -> None:
    """A coefficient correction and an absolute one are different families."""
    coefficient = synthetic_family(key="ryr", correction=CorrectionKind.COEFFICIENT)
    absolute = synthetic_family(key="ptdnc04", correction=CorrectionKind.ABSOLUTE)

    assert coefficient.correction is CorrectionKind.COEFFICIENT
    assert absolute.correction is CorrectionKind.ABSOLUTE


def test_foreign_profile_does_not_change_builtin_reading() -> None:
    """A registry with other families leaves 10IOAXX lookups untouched."""
    registry = build_registry(
        [
            *PROFILES.values(),
            synthetic_profile(
                family=synthetic_family(
                    key="foreign", layout=_PendingLayout, has_service_block=False
                ),
                model="N4AIA99",
                product_ids=(9999,),
            ),
        ]
    )
    assert profile_for_model("10IOA08", registry) is require_profile("10IOA08")
    assert profile_for_model("N4AIA99", registry).family.has_service_block is False


def test_mask_layout_builds_the_mask_components(mock_modbus_unit) -> None:
    """The layout, not the device, decides which components exist."""
    layout = IOAXXLayout(mock_modbus_unit, require_profile("10IOA04"))
    assert layout.state_component().__class__.__name__ == "IOAXXState"
    assert layout.settings_component().__class__.__name__ == "IOAXXSettings"


def test_mask_layout_skips_the_settings_block(mock_modbus_unit) -> None:
    """A family without the service block gets no settings component."""
    profile = synthetic_profile(family=synthetic_family(has_service_block=False), model="X1")
    layout = IOAXXLayout(mock_modbus_unit, profile)
    assert layout.settings_component() is None


def test_a_family_supports_every_standard_rate_by_default() -> None:
    """A family that says nothing accepts the whole code table."""
    assert family_for("10ioaxx").baudrates == tuple(BAUDRATES.values())


def test_a_family_can_narrow_its_rate_set() -> None:
    """A family with a shorter table exposes only its own rates."""
    narrow = synthetic_family(key="n43vd04", baudrates=(1200, 9600, 19200))

    assert narrow.baudrates == (1200, 9600, 19200)


def test_analog_channel_identity_is_the_terminal() -> None:
    """Two voltage inputs of the same range stay two channels, keyed by terminal."""
    profile = require_profile("R4D7G04")
    v1, v2 = profile.analog_inputs[1], profile.analog_inputs[2]

    assert (v1.key, v2.key) == ("v1", "v2")
    assert (v1.terminal, v2.terminal) == ("V1", "V2")
    assert (v1.quantity, v2.quantity) == ("voltage", "voltage")
    assert (v1.maximum, v2.maximum) == (10, 24)
    assert v1.decode(1194) == pytest.approx(11.94)


def test_profile_without_product_id_is_allowed_when_the_family_has_none() -> None:
    """R4D7G04 has no Product ID register, so its profile declares no IDs."""
    profile = require_profile("R4D7G04")

    assert profile.product_ids == ()
    assert profile.family.has_product_id is False


@pytest.mark.parametrize(
    ("channel", "match"),
    [
        (
            AnalogChannel(quantity="voltage", unit="V", scale=0.01, terminal="V1"),
            "key is required",
        ),
        (
            AnalogChannel(quantity="voltage", unit="V", scale=0.01, key="v1"),
            "terminal is required",
        ),
    ],
)
def test_analog_channel_needs_a_key_and_a_terminal(channel: AnalogChannel, match: str) -> None:
    """A channel without an identity would be unreachable or ambiguous."""
    with pytest.raises(ValueError, match=match):
        synthetic_profile(analog_inputs=(channel,))


def test_duplicate_analog_keys_are_rejected() -> None:
    """Two channels with one key would read the same register."""
    first = AnalogChannel(quantity="voltage", unit="V", scale=0.01, key="v1", terminal="V1")
    second = AnalogChannel(quantity="voltage", unit="V", scale=0.01, key="v1", terminal="V2")
    with pytest.raises(ValueError, match="duplicate analog channel key"):
        synthetic_profile(analog_inputs=(first, second))


def test_duplicate_analog_terminals_are_rejected() -> None:
    """Two channels cannot claim the same terminal."""
    first = AnalogChannel(quantity="voltage", unit="V", scale=0.01, key="v1", terminal="V1")
    second = AnalogChannel(quantity="voltage", unit="V", scale=0.01, key="v2", terminal="V1")
    with pytest.raises(ValueError, match="duplicate analog channel terminal"):
        synthetic_profile(analog_inputs=(first, second))


def test_profile_with_an_id_is_rejected_for_a_family_without_the_register() -> None:
    """A family without the register cannot carry an ID that would never be read."""
    with pytest.raises(ValueError, match="must not declare"):
        synthetic_profile(family=FAMILY_R4D7G04, model="R4D7G04X", product_ids=(1,))


def test_profile_without_an_id_is_rejected_for_a_family_with_the_register() -> None:
    """A family that reports a Product ID needs at least one profile value."""
    with pytest.raises(ValueError, match="required"):
        synthetic_profile(product_ids=())


def test_zero_product_id_is_rejected() -> None:
    """Zero means the register did not answer, so it is not a model."""
    with pytest.raises(ValueError, match="did not answer"):
        synthetic_profile(product_ids=(0,))
