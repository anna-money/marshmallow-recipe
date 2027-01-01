import re
from collections.abc import Callable

import marshmallow
import pytest

import marshmallow_recipe as mr

from .conftest import Serializer, WithBicValidate, WithCountryValidate, WithCurrencyValidate, WithIbanValidate


class TestCurrency:
    @pytest.mark.parametrize("currency", ["GBP", "EUR", "USD", "AUD"])
    def test_valid_currency(self, currency: str) -> None:
        validator = mr.validators.currency()
        validator(currency)

    @pytest.mark.parametrize(
        "currency",
        [
            pytest.param("", id="empty"),
            pytest.param("ZZZ", id="unknown"),
            pytest.param("GPB", id="typo"),
            pytest.param("HRK", id="withdrawn"),
            pytest.param("GB", id="too_short"),
            pytest.param("GBPP", id="too_long"),
            pytest.param("gbp", id="lowercase"),
            pytest.param("GBp", id="mixed_case"),
            pytest.param("826", id="digits"),
            pytest.param("GB1", id="letters_and_digit"),
            pytest.param(" GBP", id="leading_space"),
            pytest.param("GBP ", id="trailing_space"),
            pytest.param("GBP\n", id="trailing_line_break"),
            pytest.param("\nGBP", id="leading_line_break"),
            pytest.param("GB\n", id="line_break_instead_of_letter"),
            pytest.param("GB\u0420", id="cyrillic_er"),
            pytest.param("\uff27\uff22\uff30", id="fullwidth"),
        ],
    )
    def test_invalid_currency(self, currency: str) -> None:
        validator = mr.validators.currency()
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator(currency)
        assert exc.value.messages == ["Not a valid currency code."]

    def test_custom_error_message(self) -> None:
        validator = mr.validators.currency(error="Invalid currency: {input}")
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator("gbp")
        assert exc.value.messages == ["Invalid currency: gbp"]


class TestCountry:
    @pytest.mark.parametrize("country", ["GB", "AU", "US", "IM"])
    def test_valid_country(self, country: str) -> None:
        validator = mr.validators.country()
        validator(country)

    @pytest.mark.parametrize(
        "country",
        [
            pytest.param("", id="empty"),
            pytest.param("ZZ", id="unknown"),
            pytest.param("UK", id="not_iso"),
            pytest.param("XK", id="user_assigned"),
            pytest.param("G", id="too_short"),
            pytest.param("GBR", id="too_long"),
            pytest.param("gb", id="lowercase"),
            pytest.param("Gb", id="mixed_case"),
            pytest.param("82", id="digits"),
            pytest.param("G1", id="letter_and_digit"),
            pytest.param(" GB", id="leading_space"),
            pytest.param("GB ", id="trailing_space"),
            pytest.param("GB\n", id="trailing_line_break"),
            pytest.param("\nGB", id="leading_line_break"),
            pytest.param("G\n", id="line_break_instead_of_letter"),
            pytest.param("G\u0412", id="cyrillic_ve"),
            pytest.param("\uff27\uff22", id="fullwidth"),
        ],
    )
    def test_invalid_country(self, country: str) -> None:
        validator = mr.validators.country()
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator(country)
        assert exc.value.messages == ["Not a valid country code."]

    def test_custom_error_message(self) -> None:
        validator = mr.validators.country(error="Invalid country: {input}")
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator("gb")
        assert exc.value.messages == ["Invalid country: gb"]


class TestIban:
    @pytest.mark.parametrize("iban", ["GB29NWBK60161331926819", "DE89370400440532013000", "XK051212012345678906"])
    def test_valid_iban(self, iban: str) -> None:
        validator = mr.validators.iban()
        validator(iban)

    @pytest.mark.parametrize(
        "iban",
        [
            pytest.param("", id="empty"),
            pytest.param("GB28NWBK60161331926819", id="checksum"),
            pytest.param("GB29NWBK6016133192681", id="too_short"),
            pytest.param("GB29NWBK601613319268190", id="too_long"),
            pytest.param("ZZ29NWBK60161331926819", id="unknown_country"),
            pytest.param("GB29 NWBK 6016 1331 9268 19", id="spaces"),
            pytest.param("gb29nwbk60161331926819", id="lowercase"),
            pytest.param("GB29NWBK60161331926819\n", id="trailing_line_break"),
            pytest.param("GB29NWBK6016133192681\u0669", id="non_ascii_digit"),
            pytest.param("60161331926819", id="account_number"),
        ],
    )
    def test_invalid_iban(self, iban: str) -> None:
        validator = mr.validators.iban()
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator(iban)
        assert exc.value.messages == ["Not a valid IBAN."]

    def test_custom_error_message(self) -> None:
        validator = mr.validators.iban(error="Invalid IBAN: {input}")
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator("42")
        assert exc.value.messages == ["Invalid IBAN: 42"]


class TestBic:
    @pytest.mark.parametrize("bic", ["NWBKGB2L", "NWBKGB2LXXX", "NLPRXKPR"])
    def test_valid_bic(self, bic: str) -> None:
        validator = mr.validators.bic()
        validator(bic)

    @pytest.mark.parametrize(
        "bic",
        [
            pytest.param("", id="empty"),
            pytest.param("NWBKGB2", id="too_short"),
            pytest.param("NWBKGB2LX", id="between_lengths"),
            pytest.param("NWBKGB2LXXXX", id="too_long"),
            pytest.param("NWBKZZ2L", id="unknown_country"),
            pytest.param("nwbkgb2l", id="lowercase"),
            pytest.param("NWBK GB2L", id="space"),
            pytest.param("NWBKGB2L\n", id="trailing_line_break"),
            pytest.param("NWBKGB2\u0141", id="non_ascii_letter"),
        ],
    )
    def test_invalid_bic(self, bic: str) -> None:
        validator = mr.validators.bic()
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator(bic)
        assert exc.value.messages == ["Not a valid BIC."]

    def test_custom_error_message(self) -> None:
        validator = mr.validators.bic(error="Invalid BIC: {input}")
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator("42")
        assert exc.value.messages == ["Invalid BIC: 42"]


class TestMissingExtra:
    @pytest.mark.parametrize(
        ("factory", "package"),
        [
            pytest.param(mr.validators.currency, "pycountry", id="currency"),
            pytest.param(mr.validators.country, "pycountry", id="country"),
            pytest.param(mr.validators.iban, "schwifty", id="iban"),
            pytest.param(mr.validators.bic, "schwifty", id="bic"),
        ],
    )
    def test_import_error(
        self, monkeypatch: pytest.MonkeyPatch, factory: Callable[[], mr.ValidationFunc], package: str
    ) -> None:
        monkeypatch.setattr(mr.validators, package, None)
        with pytest.raises(ImportError) as exc:
            factory()
        assert str(exc.value) == f"{package} is not installed: pip install 'marshmallow-recipe[{package}]'"


class TestEmail:
    def test_valid(self) -> None:
        validator = mr.validators.email()
        validator("user@example.com")

    def test_invalid(self) -> None:
        validator = mr.validators.email()
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator("user@")
        assert exc.value.messages == ["Not a valid email address."]

    def test_custom_error_message(self) -> None:
        validator = mr.validators.email(error="Invalid email: {input}")
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator("invalid")
        assert exc.value.messages == ["Invalid email: invalid"]


class TestRegexp:
    @pytest.mark.parametrize("pattern", [r"^[a-z]+$", re.compile(r"^[a-z]+$")])
    def test_valid(self, pattern: re.Pattern | str) -> None:
        validator = mr.validators.regexp(pattern)
        validator("abc")

    @pytest.mark.parametrize("pattern", [r"^[a-z]+$", re.compile(r"^[a-z]+$")])
    def test_invalid(self, pattern: re.Pattern | str) -> None:
        validator = mr.validators.regexp(pattern)
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator("42")
        assert exc.value.messages == ["String does not match expected pattern."]

    def test_custom_error_message(self) -> None:
        validator = mr.validators.regexp(r"^[a-z]+$", error="Must be lowercase letters only")
        with pytest.raises(marshmallow.ValidationError) as exc:
            validator("123")
        assert exc.value.messages == ["Must be lowercase letters only"]


class TestValidatorsDump:
    @pytest.mark.parametrize(
        ("schema_type", "obj", "expected"),
        [
            pytest.param(WithCurrencyValidate, WithCurrencyValidate(value="GBP"), b'{"value":"GBP"}', id="currency"),
            pytest.param(WithCountryValidate, WithCountryValidate(value="GB"), b'{"value":"GB"}', id="country"),
            pytest.param(
                WithIbanValidate,
                WithIbanValidate(value="GB29NWBK60161331926819"),
                b'{"value":"GB29NWBK60161331926819"}',
                id="iban",
            ),
            pytest.param(WithBicValidate, WithBicValidate(value="NWBKGB2L"), b'{"value":"NWBKGB2L"}', id="bic"),
        ],
    )
    def test_valid(self, impl: Serializer, schema_type: type, obj: object, expected: bytes) -> None:
        result = impl.dump(schema_type, obj)
        assert result == expected

    @pytest.mark.parametrize(
        ("schema_type", "obj", "error_messages"),
        [
            pytest.param(
                WithCurrencyValidate,
                WithCurrencyValidate(value="GBP\n"),
                {"value": ["Not a valid currency code."]},
                id="currency",
            ),
            pytest.param(
                WithCountryValidate,
                WithCountryValidate(value="GB\n"),
                {"value": ["Not a valid country code."]},
                id="country",
            ),
            pytest.param(
                WithIbanValidate,
                WithIbanValidate(value="GB28NWBK60161331926819"),
                {"value": ["Not a valid IBAN."]},
                id="iban",
            ),
            pytest.param(WithBicValidate, WithBicValidate(value="NWBKZZ2L"), {"value": ["Not a valid BIC."]}, id="bic"),
        ],
    )
    def test_invalid(
        self, impl: Serializer, schema_type: type, obj: object, error_messages: dict[str, list[str]]
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(schema_type, obj)
        if impl.supports_proper_validation_errors_on_dump:
            assert exc.value.messages == error_messages


class TestValidatorsLoad:
    @pytest.mark.parametrize(
        ("schema_type", "data", "expected"),
        [
            pytest.param(WithCurrencyValidate, b'{"value":"GBP"}', WithCurrencyValidate(value="GBP"), id="currency"),
            pytest.param(WithCountryValidate, b'{"value":"GB"}', WithCountryValidate(value="GB"), id="country"),
            pytest.param(
                WithIbanValidate,
                b'{"value":"GB29NWBK60161331926819"}',
                WithIbanValidate(value="GB29NWBK60161331926819"),
                id="iban",
            ),
            pytest.param(WithBicValidate, b'{"value":"NWBKGB2L"}', WithBicValidate(value="NWBKGB2L"), id="bic"),
        ],
    )
    def test_valid(self, impl: Serializer, schema_type: type, data: bytes, expected: object) -> None:
        result = impl.load(schema_type, data)
        assert result == expected

    @pytest.mark.parametrize(
        ("schema_type", "data", "error_messages"),
        [
            pytest.param(
                WithCurrencyValidate, b'{"value":"GBP\\n"}', {"value": ["Not a valid currency code."]}, id="currency"
            ),
            pytest.param(
                WithCountryValidate, b'{"value":"GB\\n"}', {"value": ["Not a valid country code."]}, id="country"
            ),
            pytest.param(
                WithIbanValidate, b'{"value":"GB28NWBK60161331926819"}', {"value": ["Not a valid IBAN."]}, id="iban"
            ),
            pytest.param(WithBicValidate, b'{"value":"NWBKZZ2L"}', {"value": ["Not a valid BIC."]}, id="bic"),
        ],
    )
    def test_invalid(
        self, impl: Serializer, schema_type: type, data: bytes, error_messages: dict[str, list[str]]
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(schema_type, data)
        assert exc.value.messages == error_messages
