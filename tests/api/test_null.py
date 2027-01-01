import dataclasses
import datetime
import decimal
import uuid
from collections.abc import Sequence
from typing import Annotated, Any, Literal, NewType

import marshmallow
import pytest

import marshmallow_recipe as mr

from .conftest import (
    Priority,
    Serializer,
    SimpleTypes,
    Status,
    ValueOf,
    WithIntDefault,
    WithIntDefaultNone,
    WithIntNoneError,
    WithIntRequiredError,
    WithSnakeCase,
)

REQUIRED_ERROR = "Missing data for required field."
NULL_ERROR = "Field may not be null."

UserId = NewType("UserId", int)
type IntAlias = int
type OptionalIntAlias = int | None
type OptionalUnionAlias = int | str | None

NOT_NULLABLE_TYPES: list[Any] = [
    str,
    int,
    float,
    bool,
    bytes,
    decimal.Decimal,
    datetime.date,
    datetime.datetime,
    datetime.time,
    uuid.UUID,
    Status,
    Priority,
    Literal["a"],
    Literal[1],
    Literal[True],
    SimpleTypes,
    list[int],
    Sequence[int],
    set[int],
    frozenset[int],
    tuple[int, ...],
    dict[str, int],
    int | str,
    UserId,
    IntAlias,
    Annotated[int, mr.meta(validate=lambda x: x > 0)],
]
NULLABLE_TYPES: list[Any] = [
    Any,
    int | None,
    int | str | None,
    SimpleTypes | None,
    list[int] | None,
    OptionalIntAlias,
    Annotated[int | None, mr.meta(validate=lambda x: x > 0)],
    Annotated[OptionalUnionAlias, mr.meta(description="id")],
    Annotated[OptionalIntAlias, mr.meta(description="id")],
]


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class WithItemValidation:
    items: list[int] = dataclasses.field(metadata=mr.list_meta(validate_item=lambda x: x is not None and x > 0))


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class WithOptionalItemValidation:
    items: list[int | None] = dataclasses.field(metadata=mr.list_meta(validate_item=lambda x: x is not None and x > 0))


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class WithDefaultFactory:
    value: list[int] = dataclasses.field(default_factory=list)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class WithNestedNulls:
    nested: ValueOf[int]
    items: list[ValueOf[int]]
    lookup: dict[str, ValueOf[int]]


@pytest.fixture
def skip_if_no_root_non_dataclasses(impl: Serializer) -> None:
    if not impl.supports_root_non_dataclasses:
        pytest.skip("dataclass required")  # ty: ignore[invalid-argument-type, too-many-positional-arguments]


class TestNullDump:
    @pytest.mark.parametrize(
        ("none_value_handling", "error"),
        [
            (None, REQUIRED_ERROR),
            (mr.NoneValueHandling.IGNORE, REQUIRED_ERROR),
            (mr.NoneValueHandling.INCLUDE, NULL_ERROR),
        ],
    )
    @pytest.mark.parametrize("value_type", NOT_NULLABLE_TYPES, ids=str)
    def test_not_nullable(
        self, impl: Serializer, value_type: Any, none_value_handling: mr.NoneValueHandling | None, error: str
    ) -> None:
        obj = ValueOf[Any](value=None)
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(ValueOf[value_type], obj, none_value_handling=none_value_handling)
        assert exc.value.messages == {"value": [error]}

    @pytest.mark.parametrize(
        ("none_value_handling", "expected"),
        [(None, b"{}"), (mr.NoneValueHandling.IGNORE, b"{}"), (mr.NoneValueHandling.INCLUDE, b'{"value":null}')],
    )
    @pytest.mark.parametrize("value_type", NULLABLE_TYPES, ids=str)
    def test_nullable(
        self, impl: Serializer, value_type: Any, none_value_handling: mr.NoneValueHandling | None, expected: bytes
    ) -> None:
        obj = ValueOf[Any](value=None)
        result = impl.dump(ValueOf[value_type], obj, none_value_handling=none_value_handling)
        assert result == expected

    @pytest.mark.parametrize("none_value_handling", [None, mr.NoneValueHandling.INCLUDE])
    def test_missing(self, impl: Serializer, none_value_handling: mr.NoneValueHandling | None) -> None:
        obj = ValueOf[Any](value=mr.MISSING)
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(ValueOf[int], obj, none_value_handling=none_value_handling)
        assert exc.value.messages == {"value": [REQUIRED_ERROR]}

    @pytest.mark.parametrize("cls", [WithIntDefault, WithIntDefaultNone, WithDefaultFactory])
    def test_default(self, impl: Serializer, cls: Any) -> None:
        result = impl.dump(cls, cls(value=None))
        assert result == b"{}"

    @pytest.mark.parametrize("cls", [WithIntDefault, WithIntDefaultNone, WithDefaultFactory])
    def test_default_include(self, impl: Serializer, cls: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(cls, cls(value=None), none_value_handling=mr.NoneValueHandling.INCLUDE)
        assert exc.value.messages == {"value": [NULL_ERROR]}

    def test_custom_required_error(self, impl: Serializer) -> None:
        cls: Any = WithIntRequiredError
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(cls, cls(value=None))
        assert exc.value.messages == {"value": ["Custom required message"]}

    def test_custom_none_error(self, impl: Serializer) -> None:
        cls: Any = WithIntNoneError
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(cls, cls(value=None), none_value_handling=mr.NoneValueHandling.INCLUDE)
        assert exc.value.messages == {"value": ["Custom none message"]}

    def test_all_fields_are_reported(self, impl: Serializer) -> None:
        cls: Any = WithSnakeCase
        obj = cls(first_name=None, last_name="Doe", email_address=None)
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(cls, obj, naming_case=mr.CAMEL_CASE)
        assert exc.value.messages == {"firstName": [REQUIRED_ERROR], "emailAddress": [REQUIRED_ERROR]}

    @pytest.mark.parametrize(
        ("value_type", "value", "errors"),
        [
            (list[int], [1, None], {1: [NULL_ERROR]}),
            (Sequence[int], [1, None], {1: [NULL_ERROR]}),
            (set[int], {None}, {0: [NULL_ERROR]}),
            (frozenset[int], frozenset({None}), {0: [NULL_ERROR]}),
            (tuple[int, ...], (1, None), {1: [NULL_ERROR]}),
            (list[list[int]], [[None]], {0: {0: [NULL_ERROR]}}),
            (list[SimpleTypes], [None], {0: [NULL_ERROR]}),
            (list[int | str], [None], {0: [NULL_ERROR]}),
            (dict[str, int], {"a": 1, "b": None}, {"b": {"value": [NULL_ERROR]}}),
            (dict[str, list[int]], {"a": [None]}, {"a": {"value": {0: [NULL_ERROR]}}}),
        ],
        ids=str,
    )
    def test_not_nullable_item(self, impl: Serializer, value_type: Any, value: Any, errors: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(ValueOf[value_type], ValueOf[Any](value=value))
        assert exc.value.messages == {"value": errors}

    @pytest.mark.parametrize(
        ("value_type", "value", "expected"),
        [
            (list[int | None], [1, None], b'{"value":[1,null]}'),
            (list[Any], [1, None], b'{"value":[1,null]}'),
            (set[int | None], {None}, b'{"value":[null]}'),
            (tuple[int | None, ...], (1, None), b'{"value":[1,null]}'),
            (list[SimpleTypes | None], [None], b'{"value":[null]}'),
            (dict[str, int | None], {"a": None}, b'{"value":{"a":null}}'),
            (dict[str, Any], {"a": None}, b'{"value":{"a":null}}'),
        ],
        ids=str,
    )
    def test_nullable_item(self, impl: Serializer, value_type: Any, value: Any, expected: bytes) -> None:
        result = impl.dump(ValueOf[value_type], ValueOf[Any](value=value))
        assert result == expected

    def test_dict_key(self, impl: Serializer) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(ValueOf[dict[int, int]], ValueOf[Any](value={None: 1}))
        messages: Any = exc.value.messages
        assert {field: {str(key): error for key, error in errors.items()} for field, errors in messages.items()} == {
            "value": {"None": {"key": [NULL_ERROR]}}
        }

    def test_item_validation(self, impl: Serializer) -> None:
        cls: Any = WithItemValidation
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(cls, cls(items=[None, 1, -1]))
        assert exc.value.messages == {"items": {0: [NULL_ERROR], 2: ["Invalid value."]}}

    def test_item_validation_skips_null(self, impl: Serializer) -> None:
        result = impl.dump(WithOptionalItemValidation, WithOptionalItemValidation(items=[None, 1]))
        assert result == b'{"items":[null,1]}'

    @pytest.mark.parametrize(
        ("none_value_handling", "error"), [(None, REQUIRED_ERROR), (mr.NoneValueHandling.INCLUDE, NULL_ERROR)]
    )
    def test_nested(self, impl: Serializer, none_value_handling: mr.NoneValueHandling | None, error: str) -> None:
        value: Any = ValueOf[Any](value=None)
        obj = WithNestedNulls(nested=value, items=[ValueOf[int](value=1), value], lookup={"a": value})
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(WithNestedNulls, obj, none_value_handling=none_value_handling)
        assert exc.value.messages == {
            "nested": {"value": [error]},
            "items": {1: {"value": [error]}},
            "lookup": {"a": {"value": {"value": [error]}}},
        }

    @pytest.mark.usefixtures("skip_if_no_root_non_dataclasses")
    @pytest.mark.parametrize(
        ("cls", "value", "errors"),
        [
            (int, None, [NULL_ERROR]),
            (int | str, None, ["Value does not match any union variant"]),
            (list[int], [1, None], {1: [NULL_ERROR]}),
            (set[int], {None}, {0: [NULL_ERROR]}),
            (dict[str, int], {"a": None}, {"a": {"value": [NULL_ERROR]}}),
            (dict[int, int], {None: 1}, {"None": {"key": [NULL_ERROR]}}),
        ],
        ids=str,
    )
    def test_not_nullable_root(self, impl: Serializer, cls: Any, value: Any, errors: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(cls, value)
        assert exc.value.messages == errors

    @pytest.mark.usefixtures("skip_if_no_root_non_dataclasses")
    @pytest.mark.parametrize(
        ("cls", "value", "expected"),
        [
            (Any, None, b"null"),
            (int | None, None, b"null"),
            (int | str | None, None, b"null"),
            (SimpleTypes | None, None, b"null"),
            (list[int | None], [1, None], b"[1,null]"),
            (list[Any], [None], b"[null]"),
            (dict[str, int | None], {"a": None}, b'{"a":null}'),
        ],
        ids=str,
    )
    def test_nullable_root(self, impl: Serializer, cls: Any, value: Any, expected: bytes) -> None:
        result = impl.dump(cls, value)
        assert result == expected


class TestNullLoad:
    @pytest.mark.parametrize("data", [b"{}", b'{"value":null}'])
    @pytest.mark.parametrize(
        "value_type",
        [
            Annotated[OptionalUnionAlias, mr.meta(description="id")],
            Annotated[OptionalIntAlias, mr.meta(description="id")],
        ],
        ids=str,
    )
    def test_annotated_optional_alias(self, impl: Serializer, value_type: Any, data: bytes) -> None:
        result = impl.load(ValueOf[value_type], data)
        assert result == ValueOf[Any](value=None)

    def test_absent_with_default_none(self, impl: Serializer) -> None:
        cls: Any = WithIntDefaultNone
        result = impl.load(cls, b"{}")
        assert result == cls(value=None)

    def test_null_with_default_none(self, impl: Serializer) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(WithIntDefaultNone, b'{"value":null}')
        assert exc.value.messages == {"value": [NULL_ERROR]}
