import re
from collections.abc import Callable
from typing import Any

import marshmallow

from .validation import ValidationFunc, email_validate, regexp_validate

try:
    import pycountry
except ImportError:
    pycountry = None

try:
    import schwifty
except ImportError:
    schwifty = None

__all__ = ("bic", "country", "currency", "email", "iban", "regexp")


def __require(module: Any, name: str) -> Any:
    if module is None:
        raise ImportError(f"{name} is not installed: pip install 'marshmallow-recipe[{name}]'")
    return module


def __create_validator(is_valid: Callable[[str], bool], error: str) -> ValidationFunc:
    def _validator(value: str) -> None:
        if not is_valid(value):
            raise marshmallow.ValidationError(error.format(input=value))

    return _validator


def bic(*, error: str | None = None) -> ValidationFunc:
    """Create a validator for a BIC (SWIFT code), such as "NWBKGB2L". Needs the ``schwifty`` extra.

    Only the compact uppercase form is accepted. The bank itself is not looked up.

    Args:
        error: Custom error message on validation failure. Can contain ``{input}``.
    """
    lib = __require(schwifty, "schwifty")

    def _is_valid(value: str) -> bool:
        try:
            return value.isascii() and str(lib.BIC(value)) == value
        except lib.exceptions.SchwiftyException:
            return False

    return __create_validator(_is_valid, error or "Not a valid BIC.")


def country(*, error: str | None = None) -> ValidationFunc:
    """Create a validator for an ISO 3166-1 alpha-2 country code, such as "GB". Needs the ``pycountry`` extra.

    Args:
        error: Custom error message on validation failure. Can contain ``{input}``.
    """
    codes = frozenset(item.alpha_2 for item in __require(pycountry, "pycountry").countries)
    return __create_validator(codes.__contains__, error or "Not a valid country code.")


def currency(*, error: str | None = None) -> ValidationFunc:
    """Create a validator for an ISO 4217 currency code, such as "GBP". Needs the ``pycountry`` extra.

    Withdrawn codes, such as "HRK", are rejected, on dump too.

    Args:
        error: Custom error message on validation failure. Can contain ``{input}``.
    """
    codes = frozenset(item.alpha_3 for item in __require(pycountry, "pycountry").currencies)
    return __create_validator(codes.__contains__, error or "Not a valid currency code.")


def email(*, error: str | None = None) -> ValidationFunc:
    """Create a validator for an email address. The same as ``mr.email_validate``.

    Args:
        error: Custom error message on validation failure.
    """
    return email_validate(error=error)


def iban(*, error: str | None = None) -> ValidationFunc:
    """Create a validator for an IBAN, such as "GB29NWBK60161331926819". Needs the ``schwifty`` extra.

    Checks the country, the length, the structure and the checksum. Only the compact uppercase form is accepted.

    Args:
        error: Custom error message on validation failure. Can contain ``{input}``.
    """
    lib = __require(schwifty, "schwifty")

    def _is_valid(value: str) -> bool:
        try:
            return value.isascii() and str(lib.IBAN(value)) == value
        except lib.exceptions.SchwiftyException:
            return False

    return __create_validator(_is_valid, error or "Not a valid IBAN.")


def regexp(pattern: re.Pattern | str, *, error: str | None = None) -> ValidationFunc:
    """Create a validator that matches the beginning of a string. The same as ``mr.regexp_validate``.

    Args:
        pattern: Regular expression pattern or compiled re.Pattern.
        error: Custom error message on validation failure.
    """
    return regexp_validate(pattern, error=error)
