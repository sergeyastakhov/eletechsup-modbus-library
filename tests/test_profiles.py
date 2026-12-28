"""Families, profiles, registry lookups and the extension contract."""

from __future__ import annotations

from types import MappingProxyType

import pytest
from support import build_without_settings, synthetic_family, synthetic_profile

import eletechsup_modbus_library as library
from eletechsup_modbus_library import (
    BAUDRATE_BY_CODE,
    FAMILY_R4D7G04,
    PROFILES,
    Blocks,
    CorrectionKind,
    DeviceFamily,
    UnknownFamilyError,
    UnknownModelError,
    build_registry,
    families,
    family_for,
    profile_for_model,
    profile_for_model_in_family,
    profile_for_product_id,
    profiles_for_family,
    require_profile,
)
from eletechsup_modbus_library.families.family_10ioaxx import build as build_10ioaxx
from eletechsup_modbus_library.families.family_r4d7g04 import build as build_r4d7g04
from eletechsup_modbus_library.families.family_ryr import build as build_ryr
from eletechsup_modbus_library.profiles import AnalogInputSpec, AnalogOutputSpec, PwmOutputSpec


def _pending_build(unit: object, profile: object) -> Blocks:
    """A family whose map is documented but has no block written yet."""
    return Blocks()


MODELS = [
    "10IOA01",
    "10IOA02",
    "10IOA04",
    "10IOA08",
    "10IOA12",
    "25IOA08",
    "25IOB16",
    "25IOC32",
    "N43VD04 10 V",
    "N43VD04 20 V",
    "N43VD04 5 V",
    "N4AIA08",
    "N4AIB16",
    "N4AIC24",
    "N4DAC02",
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
    "PWM8A04",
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
        "25io",
        "n43vd04",
        "n4aia",
        "n4dac02",
        "n4via02",
        "pt21a01",
        "pta9b01",
        "pta9b01_clone",
        "ptdnc04",
        "pwm8a04",
        "r4d7g04",
        "ryr",
    )


@pytest.mark.parametrize(("model", "channels"), [("10IOA01", 1), ("10IOA12", 12)])
def test_profile_counts_match_model_name(model: str, channels: int) -> None:
    """Channel counts follow the model name."""
    profile = require_profile(model)
    assert (profile.digital_inputs, profile.digital_outputs) == (channels, channels)
    assert profile.product_ids == (1000 + channels,)


def test_profiles_use_their_family_build() -> None:
    """Every profile is read through the block builder of its own family."""
    ten = [profile for profile in PROFILES.values() if profile.family.key == "10ioaxx"]
    r4d7 = [profile for profile in PROFILES.values() if profile.family.key == "r4d7g04"]
    ryr = [profile for profile in PROFILES.values() if profile.family.key == "ryr"]
    assert {profile.family.build for profile in ten} == {build_10ioaxx}
    assert {profile.family.build for profile in r4d7} == {build_r4d7g04}
    assert {profile.family.build for profile in ryr} == {build_ryr}
    assert {profile.family.key for profile in ten} == {"10ioaxx"}
    assert {profile.family.key for profile in r4d7} == {"r4d7g04"}
    assert {profile.family.key for profile in ryr} == {"ryr"}


def test_family_lookup_works_before_a_model() -> None:
    """A caller building a form gets the family without reading a device."""
    family = family_for("10ioaxx")

    assert family is PROFILES["10IOA04"].family
    assert family.baudrates == tuple(sorted(BAUDRATE_BY_CODE.values()))
    assert (family.min_address, family.max_address) == (1, 63)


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
                family=synthetic_family(key="n4aia", build=_pending_build),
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
    with pytest.raises(TypeError, match="build"):
        synthetic_profile(build=build_10ioaxx)


def test_a_family_has_no_service_block_flag() -> None:
    """The block set comes from build(), so a second flag for it is rejected."""
    with pytest.raises(TypeError):
        synthetic_family(has_service_block=True)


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
        pytest.param({"build": 42}, id="build-not-callable-number"),
        pytest.param({"build": "mask_registers"}, id="build-as-a-string"),
        pytest.param({"build": None}, id="build-missing"),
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
        r"build must be a callable|must define|must be positive"
        r"|return-time limit|baud rate|address range|reset unit"
    )
    with pytest.raises(ValueError, match=match):
        synthetic_family(**kwargs)


def test_profiles_declare_no_hardware_variants() -> None:
    """The library has no variant mechanism: a documented difference is a profile."""
    assert not hasattr(require_profile("PTDNC04 A"), "variants")
    assert not hasattr(require_profile("10IOA08"), "variants")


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
    pt21: AnalogInputSpec = require_profile("PT21A01 B").analog_inputs[0]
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


def test_sensor_type_is_not_a_variant() -> None:
    """PTDNC04 keeps one profile per range: the sensor type does not change the map."""
    profile = require_profile("PTDNC04 A")
    assert not hasattr(profile, "variants")
    assert [channel.quantity for channel in profile.analog_inputs] == [
        "temperature",
        "resistance",
    ] * 4
    assert not hasattr(require_profile("PT21A01 A"), "variants")


@pytest.mark.parametrize(
    "channel",
    [
        pytest.param(
            AnalogInputSpec(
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
            AnalogInputSpec(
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
def test_channel_limits_without_width_are_rejected(channel: AnalogInputSpec) -> None:
    """A channel whose limits cannot be satisfied is rejected at construction."""
    with pytest.raises(ValueError, match="have no width"):
        synthetic_profile(analog_inputs=(channel,))


@pytest.mark.parametrize("article", ["10IOA0112VR", "10IOA0124V", "10IOA0412V-C"])
def test_catalogue_articles_are_not_profiles(article: str) -> None:
    """A catalogue article differs in hardware only, so it has no profile of its own."""
    assert profile_for_model(article) is None


def test_unknown_product_id_is_none() -> None:
    """A product ID the registry does not know is not guessed."""
    assert profile_for_product_id("10ioaxx", 9999) is None


def test_analog_channel_decodes_signed_and_scaled_values() -> None:
    """A channel knows its unit, scale and sign."""
    temperature = AnalogInputSpec(quantity="temperature", unit="°C", scale=0.1, signed=True)
    current = AnalogInputSpec(quantity="current", unit="mA", scale=1.0, signed=True)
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
                family=synthetic_family(key="foreign", build=_pending_build),
                model="N4AIA99",
                product_ids=(9999,),
            ),
        ]
    )
    assert profile_for_model("10IOA08", registry) is require_profile("10IOA08")
    assert profile_for_model("N4AIA99", registry).family.key == "foreign"


def test_build_creates_the_blocks_of_the_family(mock_modbus_unit) -> None:
    """The family build, not the device, decides which blocks exist."""
    blocks = build_10ioaxx(mock_modbus_unit, require_profile("10IOA04"))
    assert blocks.digital is not None
    assert blocks.digital.outputs[0].__class__.__name__ == "DigitalOutput"
    assert blocks.settings is not None
    assert blocks.settings.address is None


def test_build_decides_which_blocks_exist(mock_modbus_unit) -> None:
    """The build function alone decides the blocks; there is no second flag."""
    profile = synthetic_profile(model="X1")

    assert build_10ioaxx(mock_modbus_unit, profile).settings is not None
    assert build_without_settings(mock_modbus_unit, profile).settings is None


def test_a_family_supports_every_standard_rate_by_default() -> None:
    """A family that says nothing accepts the whole code table."""
    assert family_for("10ioaxx").baudrates == tuple(BAUDRATE_BY_CODE.values())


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
            AnalogInputSpec(quantity="voltage", unit="V", scale=0.01, terminal="V1"),
            "key is required",
        ),
        (
            AnalogInputSpec(quantity="voltage", unit="V", scale=0.01, key="v1"),
            "terminal is required",
        ),
    ],
)
def test_analog_channel_needs_a_key_and_a_terminal(channel: AnalogInputSpec, match: str) -> None:
    """A channel without an identity would be unreachable or ambiguous."""
    with pytest.raises(ValueError, match=match):
        synthetic_profile(analog_inputs=(channel,))


def test_duplicate_analog_keys_are_rejected() -> None:
    """Two channels with one key would read the same register."""
    first = AnalogInputSpec(quantity="voltage", unit="V", scale=0.01, key="v1", terminal="V1")
    second = AnalogInputSpec(quantity="voltage", unit="V", scale=0.01, key="v1", terminal="V2")
    with pytest.raises(ValueError, match="duplicate analog channel key"):
        synthetic_profile(analog_inputs=(first, second))


def test_duplicate_analog_terminals_are_rejected() -> None:
    """Two channels cannot claim the same terminal."""
    first = AnalogInputSpec(quantity="voltage", unit="V", scale=0.01, key="v1", terminal="V1")
    second = AnalogInputSpec(quantity="voltage", unit="V", scale=0.01, key="v2", terminal="V1")
    with pytest.raises(ValueError, match="duplicate analog channel terminal"):
        synthetic_profile(analog_inputs=(first, second))


def test_pwm_channel_needs_a_key_and_a_terminal() -> None:
    """A PWM channel without an identity would be unreachable or ambiguous."""
    with pytest.raises(ValueError, match="PWM channel key is required"):
        synthetic_profile(pwm_outputs=(PwmOutputSpec(key="", terminal="P1"),))
    with pytest.raises(ValueError, match="PWM channel terminal is required"):
        synthetic_profile(pwm_outputs=(PwmOutputSpec(key="pwm_1", terminal=""),))


def test_duplicate_pwm_keys_and_terminals_are_rejected() -> None:
    """Two PWM channels cannot share a key or a terminal."""
    with pytest.raises(ValueError, match="duplicate PWM channel key"):
        synthetic_profile(
            pwm_outputs=(
                PwmOutputSpec(key="pwm_1", terminal="P1"),
                PwmOutputSpec(key="pwm_1", terminal="P2"),
            )
        )
    with pytest.raises(ValueError, match="duplicate PWM channel terminal"):
        synthetic_profile(
            pwm_outputs=(
                PwmOutputSpec(key="pwm_1", terminal="P1"),
                PwmOutputSpec(key="pwm_2", terminal="P1"),
            )
        )


@pytest.mark.parametrize(
    ("channel", "match"),
    [
        pytest.param(
            PwmOutputSpec(key="pwm_1", terminal="P1", frequency_min=100, frequency_max=100),
            "frequency limits",
            id="frequency-empty",
        ),
        pytest.param(
            PwmOutputSpec(key="pwm_1", terminal="P1", frequency_min=-1),
            "frequency limits",
            id="frequency-negative",
        ),
        pytest.param(
            PwmOutputSpec(key="pwm_1", terminal="P1", duty_max=101),
            "duty limits",
            id="duty-above",
        ),
        pytest.param(
            PwmOutputSpec(key="pwm_1", terminal="P1", duty_min=50, duty_max=50),
            "duty limits",
            id="duty-empty",
        ),
    ],
)
def test_pwm_limits_must_have_width(channel: PwmOutputSpec, match: str) -> None:
    """A channel whose limits are empty cannot accept any setpoint."""
    with pytest.raises(ValueError, match=match):
        synthetic_profile(pwm_outputs=(channel,))


@pytest.mark.parametrize(
    ("output", "match"),
    [
        pytest.param(
            AnalogOutputSpec(key="", terminal="O1", minimum=0.05, maximum=5.4, scale=0.01),
            "analog output key is required",
            id="key",
        ),
        pytest.param(
            AnalogOutputSpec(key="out_1", terminal="", minimum=0.05, maximum=5.4, scale=0.01),
            "analog output terminal is required",
            id="terminal",
        ),
    ],
)
def test_analog_output_needs_a_key_and_a_terminal(output: AnalogOutputSpec, match: str) -> None:
    """An output without identity cannot be addressed or described."""
    with pytest.raises(ValueError, match=match):
        synthetic_profile(analog_outputs=(output,))


def test_duplicate_analog_output_keys_and_terminals_are_rejected() -> None:
    """Two outputs cannot share a key or a terminal."""
    with pytest.raises(ValueError, match="duplicate analog output key"):
        synthetic_profile(
            analog_outputs=(
                AnalogOutputSpec(key="out_1", terminal="O1", minimum=0, maximum=1, scale=0.01),
                AnalogOutputSpec(key="out_1", terminal="O2", minimum=0, maximum=1, scale=0.01),
            )
        )
    with pytest.raises(ValueError, match="duplicate analog output terminal"):
        synthetic_profile(
            analog_outputs=(
                AnalogOutputSpec(key="out_1", terminal="O1", minimum=0, maximum=1, scale=0.01),
                AnalogOutputSpec(key="out_2", terminal="O1", minimum=0, maximum=1, scale=0.01),
            )
        )


@pytest.mark.parametrize(
    ("output", "match"),
    [
        pytest.param(
            AnalogOutputSpec(key="out_1", terminal="O1", minimum=1, maximum=1, scale=0.01),
            "have no width",
            id="empty-range",
        ),
        pytest.param(
            AnalogOutputSpec(key="out_1", terminal="O1", minimum=0, maximum=1, scale=0),
            "scale must be positive",
            id="zero-scale",
        ),
        pytest.param(
            AnalogOutputSpec(key="out_1", terminal="O1", minimum=0, maximum=1, scale=-0.01),
            "scale must be positive",
            id="negative-scale",
        ),
        pytest.param(
            AnalogOutputSpec(
                key="out_1",
                terminal="O1",
                minimum=float("-inf"),
                maximum=1,
                scale=0.01,
            ),
            "must be finite",
            id="infinite",
        ),
    ],
)
def test_analog_output_limits_must_be_usable(output: AnalogOutputSpec, match: str) -> None:
    """An output needs a finite width and a positive finite scale."""
    with pytest.raises(ValueError, match=match):
        synthetic_profile(analog_outputs=(output,))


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


def test_the_delay_limit_is_required() -> None:
    """A family has no sensible default limit, so the field has no default."""
    with pytest.raises(TypeError):
        DeviceFamily(  # type: ignore[call-arg]
            key="no-limit",
            name="NO LIMIT",
            build=build_10ioaxx,
            min_address=1,
            max_address=63,
        )


@pytest.mark.parametrize(
    ("key", "step_ms", "limit"),
    [
        ("10ioaxx", 1, 1000),
        ("25io", 1, 255),
        ("n43vd04", 40, 25),
        ("n4aia", 40, 25),
        ("n4dac02", 1, 255),
        ("n4via02", 1, 1000),
        ("pt21a01", 1, 1000),
        ("pta9b01", 1, 255),
        ("pta9b01_clone", 1, 255),
        ("ptdnc04", 1, 1000),
        ("pwm8a04", 1, 1000),
        ("r4d7g04", 40, 25),
        ("ryr", 40, 25),
    ],
)
def test_every_family_declares_its_own_delay_limit(key: str, step_ms: int, limit: int) -> None:
    """The limit is the family's fact, not a shared constant."""
    family = family_for(key)

    assert (family.bus_delay_step_ms, family.max_return_time_steps) == (step_ms, limit)


def test_the_removed_aliases_are_gone() -> None:
    """The old shared limit and its millisecond alias are not part of the API."""
    assert "MAX_RETURN_TIME_MS" not in library.__all__
    assert "MAX_RETURN_TIME_STEPS" not in library.__all__
    assert not hasattr(library, "MAX_RETURN_TIME_MS")
    assert not hasattr(library, "MAX_RETURN_TIME_STEPS")
