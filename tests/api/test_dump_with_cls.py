import dataclasses
import decimal
from typing import Annotated, Any, NewType, Protocol

import marshmallow
import pytest

import marshmallow_recipe as mr

from .conftest import (
    ConcreteChildOfGeneric,
    FrozenGeneric,
    RegularGeneric,
    Serializer,
    SimpleTypes,
    SlotsGeneric,
    User,
    Value1,
    Value2,
    ValueOf,
    WithDecimal,
    WithOptional,
    WithSnakeCase,
)

type UnionAlias = Value1 | SimpleTypes
type NestedUnionAlias = UnionAlias | RegularGeneric[int]
type NoneAlias = None
type ChildAlias = Value2 | SimpleTypes
type GenericAlias[T] = RegularGeneric[T]
ValueNewType = NewType("ValueNewType", Value1)


def _raise_value_error(_: Any) -> bool:
    raise ValueError("validator")


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class ChildWithRaisingValidator(Value1):
    extra: str = dataclasses.field(metadata=mr.meta(validate=_raise_value_error))


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class ChildWithUnsupportedField(Value1):
    extra: complex


@dataclasses.dataclass(kw_only=True)
class ProtocolBase(Protocol):  # ty: ignore[invalid-dataclass]
    value: int


@dataclasses.dataclass(kw_only=True)
class ChildOfProtocol(ProtocolBase):
    value: str  # ty: ignore[incompatible-attribute-override]


@dataclasses.dataclass(kw_only=True)
class FirstBase:
    first: int


@dataclasses.dataclass(kw_only=True)
class SecondBase:
    second: int


@dataclasses.dataclass(kw_only=True)
class ChildOfTwoBases(FirstBase, SecondBase):
    pass


def _make_regular_generic[TValue](value: TValue) -> RegularGeneric[TValue]:
    return RegularGeneric[TValue](value=value)


class TestDumpWithClsDump:
    @pytest.mark.parametrize(
        ("cls", "obj", "expected"),
        [
            pytest.param(Value1, Value1(v1="a"), b'{"v1":"a"}', id="same_class"),
            pytest.param(Value1, Value2(v1="a", v2="b"), b'{"v1":"a"}', id="base_class"),
            pytest.param(
                RegularGeneric[int], ConcreteChildOfGeneric(value=1, extra="a"), b'{"value":1}', id="generic_base_class"
            ),
        ],
    )
    def test_dataclass(self, impl: Serializer, cls: Any, obj: Any, expected: bytes) -> None:
        result = impl.dump(cls, obj)
        assert result == expected

    @pytest.mark.parametrize(
        "obj",
        [
            pytest.param(RegularGeneric(value=1), id="unsubscripted"),
            pytest.param(RegularGeneric[int](value=1), id="same_arguments"),
            pytest.param(_make_regular_generic(1), id="type_var_argument"),
            pytest.param(RegularGeneric[float](value=1), id="other_arguments"),
        ],
    )
    def test_generic_dataclass(self, impl: Serializer, obj: Any) -> None:
        result = impl.dump(RegularGeneric[int], obj)
        assert result == b'{"value":1}'

    @pytest.mark.parametrize(
        ("cls", "obj", "expected"),
        [
            pytest.param(Value1 | SimpleTypes, Value1(v1="a"), b'{"v1":"a"}', id="first"),
            pytest.param(
                Value1 | SimpleTypes, SimpleTypes(name="John", age=30), b'{"name":"John","age":30}', id="last"
            ),
            pytest.param(Value1 | None, Value1(v1="a"), b'{"v1":"a"}', id="optional"),
            pytest.param(Value1 | SimpleTypes, Value2(v1="a", v2="b"), b'{"v1":"a"}', id="base_class"),
            pytest.param(Value1 | Value2, Value2(v1="a", v2="b"), b'{"v1":"a"}', id="base_class_first"),
            pytest.param(Value2 | Value1, Value2(v1="a", v2="b"), b'{"v1":"a","v2":"b"}', id="child_class_first"),
            pytest.param(Value2 | Value1, Value1(v1="a"), b'{"v1":"a"}', id="base_class_last"),
            pytest.param(Value1 | RegularGeneric[int], RegularGeneric[int](value=1), b'{"value":1}', id="regular"),
            pytest.param(
                Value1 | RegularGeneric[int], RegularGeneric(value=1), b'{"value":1}', id="regular_unsubscripted"
            ),
            pytest.param(Value1 | SlotsGeneric[int], SlotsGeneric[int](value=1), b'{"value":1}', id="slots"),
            pytest.param(Value1 | FrozenGeneric[int], FrozenGeneric[int](value=1), b'{"value":1}', id="frozen"),
            pytest.param(Value1 | ValueOf[int], ValueOf[int](value=1), b'{"value":1}', id="frozen_slots"),
            pytest.param(
                RegularGeneric[int] | RegularGeneric[str],
                RegularGeneric(value="a"),
                b'{"value":"a"}',
                id="same_generic_other_arguments",
            ),
            pytest.param(
                RegularGeneric[str] | ConcreteChildOfGeneric,
                ConcreteChildOfGeneric(value=1, extra="a"),
                b'{"value":1,"extra":"a"}',
                id="child_class_after_generic_base_class",
            ),
            pytest.param(
                ProtocolBase | ChildOfProtocol, ChildOfProtocol(value="a"), b'{"value":"a"}', id="child_of_protocol"
            ),
            pytest.param(UnionAlias, SimpleTypes(name="John", age=30), b'{"name":"John","age":30}', id="alias"),
            pytest.param(
                NestedUnionAlias, SimpleTypes(name="John", age=30), b'{"name":"John","age":30}', id="nested_alias"
            ),
            pytest.param(NestedUnionAlias, RegularGeneric(value=1), b'{"value":1}', id="nested_alias_generic"),
        ],
    )
    def test_union(self, impl: Serializer, cls: Any, obj: Any, expected: bytes) -> None:
        if not impl.supports_root_type_alias_union:
            pytest.skip("no root unions")  # ty: ignore[invalid-argument-type, too-many-positional-arguments]
        result = impl.dump(cls, obj)
        assert result == expected

    @pytest.mark.parametrize(
        ("obj", "kwargs", "expected"),
        [
            pytest.param(
                WithSnakeCase(first_name="John", last_name="Doe", email_address="john@example.com"),
                {"naming_case": mr.CAMEL_CASE},
                b'{"firstName":"John","lastName":"Doe","emailAddress":"john@example.com"}',
                id="naming_case",
            ),
            pytest.param(
                WithOptional(required="x"),
                {"none_value_handling": mr.NoneValueHandling.INCLUDE},
                b'{"required":"x","optional_int":null,"optional_str":null}',
                id="none_value_handling",
            ),
            pytest.param(
                WithDecimal(value=decimal.Decimal("1.234")),
                {"decimal_places": 3},
                b'{"value":"1.234"}',
                id="decimal_places",
            ),
        ],
    )
    def test_union_parameters(self, impl: Serializer, obj: Any, kwargs: dict[str, Any], expected: bytes) -> None:
        if not impl.supports_root_type_alias_union:
            pytest.skip("no root unions")  # ty: ignore[invalid-argument-type, too-many-positional-arguments]
        cls: Any = WithSnakeCase | WithOptional | WithDecimal
        result = impl.dump(cls, obj, **kwargs)
        assert result == expected

    @pytest.mark.parametrize(
        ("cls", "obj"),
        [
            pytest.param(Value1, User(id=1, name="John", email="john@example.com"), id="other_class"),
            pytest.param(Value2, Value1(v1="a"), id="child_class"),
            pytest.param(Value1 | SimpleTypes, User(id=1, name="John", email="john@example.com"), id="union"),
            pytest.param(Value1 | Value2 | None, 42, id="union_not_dataclass"),
            pytest.param(Value1 | RegularGeneric[int], RegularGeneric[str](value="a"), id="union_other_arguments"),
        ],
    )
    def test_invalid(self, impl: Serializer, cls: Any, obj: Any) -> None:
        if not impl.supports_root_type_alias_union:
            pytest.skip("no root unions")  # ty: ignore[invalid-argument-type, too-many-positional-arguments]
        with pytest.raises((ValueError, marshmallow.ValidationError)):
            impl.dump(cls, obj)

    def test_none(self, impl: Serializer) -> None:
        if not impl.supports_root_non_dataclasses:
            pytest.skip("dataclass required")  # ty: ignore[invalid-argument-type, too-many-positional-arguments]
        cls: Any = int | None
        result = impl.dump(cls, None)
        assert result == b"null"


class TestMarshmallowDumpWithClsDump:
    @pytest.mark.parametrize(
        ("cls", "obj", "error"),
        [
            pytest.param(Value2, Value1(v1="a"), f"cls={Value2} is invalid, actual type is {Value1}", id="child_class"),
            pytest.param(
                Annotated[Value1, 1],
                Value1(v1="a"),
                f"cls={Annotated[Value1, 1]} is invalid, actual type is {Value1}",
                id="annotated",
            ),
            pytest.param(
                Value1 | SimpleTypes,
                User(id=1, name="John", email="john@example.com"),
                f"cls={Value1 | SimpleTypes} is invalid, actual type is {User}",
                id="union",
            ),
            pytest.param(
                Value1 | None, None, f"cls={Value1 | None} is invalid, actual type is {type(None)}", id="optional_none"
            ),
            pytest.param(
                NoneAlias, Value1(v1="a"), f"cls=NoneAlias is invalid, actual type is {Value1}", id="none_alias"
            ),
        ],
    )
    def test_invalid(self, cls: Any, obj: Any, error: str) -> None:
        with pytest.raises(ValueError) as exc_info:
            mr.dump(cls, obj)
        assert exc_info.value.args == (error,)

    @pytest.mark.parametrize(
        "cls",
        [pytest.param(Value1 | RegularGeneric[int], id="last"), pytest.param(RegularGeneric[int] | Value1, id="first")],
    )
    def test_invalid_value_in_union(self, cls: Any) -> None:
        with pytest.raises(marshmallow.ValidationError):
            mr.dump(cls, RegularGeneric[str](value="a"))

    @pytest.mark.parametrize("obj", [Value1(v1="a"), RegularGeneric[int](value=1), None])
    @pytest.mark.parametrize(
        ("cls", "error"),
        [
            pytest.param(Value1 | RegularGeneric, f"{RegularGeneric} is not subscripted", id="unsubscripted"),
            pytest.param(RegularGeneric | Value1, f"{RegularGeneric} is not subscripted", id="unsubscripted_first"),
            pytest.param(Value1 | NoneAlias, "NoneAlias is not a dataclass", id="none_alias"),
            pytest.param(Value1 | int, f"{int} is not a dataclass", id="primitive"),
            pytest.param(ValueNewType | Value1, f"{ValueNewType} is not a dataclass", id="new_type"),
            pytest.param(Annotated[Value2, 1] | Value1, f"{Annotated[Value2, 1]} is not a dataclass", id="annotated"),
            pytest.param(GenericAlias[int] | Value1, f"{GenericAlias[int]} is not a dataclass", id="generic_alias"),
        ],
    )
    def test_unsupported_union_member(self, cls: Any, obj: Any, error: str) -> None:
        with pytest.raises(ValueError) as exc_info:
            mr.dump(cls, obj)
        assert exc_info.value.args == (error,)

    @pytest.mark.parametrize(
        ("cls", "obj"),
        [
            pytest.param(Value2 | Value1, Value2(v1="a", v2=None), id="null"),  # ty: ignore[invalid-argument-type]
            pytest.param(Value2 | Value1, Value2(v1="a", v2=1), id="invalid"),  # ty: ignore[invalid-argument-type]
            pytest.param(
                Value2 | SimpleTypes | Value1,
                Value2(v1="a", v2=1),  # ty: ignore[invalid-argument-type]
                id="base_is_not_next",
            ),
            pytest.param(ChildAlias | Value1, Value2(v1="a", v2=1), id="alias"),  # ty: ignore[invalid-argument-type]
            pytest.param(
                ConcreteChildOfGeneric | RegularGeneric[int],
                ConcreteChildOfGeneric(value=1, extra=1),  # ty: ignore[invalid-argument-type]
                id="generic_base",
            ),
            pytest.param(
                FirstBase | SecondBase,
                ChildOfTwoBases(first="a", second=1),  # ty: ignore[invalid-argument-type]
                id="other_base",
            ),
        ],
    )
    def test_rejected_by_own_member(self, cls: Any, obj: Any) -> None:
        with pytest.raises(marshmallow.ValidationError):
            mr.dump(cls, obj)

    @pytest.mark.parametrize(
        ("obj", "error"),
        [
            pytest.param(ChildWithRaisingValidator(v1="a", extra="b"), "validator", id="raising_validator"),
            pytest.param(
                ChildWithUnsupportedField(v1="a", extra=1j), f"Unsupported t={complex}", id="unsupported_field"
            ),
        ],
    )
    def test_error_of_own_member_is_raised(self, obj: Any, error: str) -> None:
        cls: Any = type(obj) | Value1
        with pytest.raises(ValueError) as exc_info:
            mr.dump(cls, obj)
        assert exc_info.value.args == (error,)


class TestDumpManyWithClsDump:
    def test_union(self) -> None:
        cls: Any = Value1 | RegularGeneric[int]
        result = mr.dump_many(cls, [Value1(v1="a"), RegularGeneric[int](value=1), Value2(v1="b", v2="c")])
        assert result == [{"v1": "a"}, {"value": 1}, {"v1": "b"}]

    @pytest.mark.parametrize("value", [None, 1])
    def test_invalid_child_is_not_dumped_as_base(self, value: Any) -> None:
        cls: Any = Value2 | Value1
        with pytest.raises(marshmallow.ValidationError):
            mr.dump_many(cls, [Value1(v1="a"), Value2(v1="a", v2=value)])

    def test_union_parameters(self) -> None:
        cls: Any = WithSnakeCase | WithOptional | WithDecimal
        result = mr.dump_many(
            cls,
            [
                WithSnakeCase(first_name="John", last_name="Doe", email_address="john@example.com"),
                WithOptional(required="x"),
                WithDecimal(value=decimal.Decimal("1.234")),
            ],
            naming_case=mr.CAMEL_CASE,
            none_value_handling=mr.NoneValueHandling.INCLUDE,
            decimal_places=3,
        )
        assert result == [
            {"firstName": "John", "lastName": "Doe", "emailAddress": "john@example.com"},
            {"required": "x", "optionalInt": None, "optionalStr": None},
            {"value": "1.234"},
        ]

    def test_base_class(self) -> None:
        result = mr.dump_many(Value1, [Value2(v1="a", v2="b"), Value1(v1="c")])
        assert result == [{"v1": "a"}, {"v1": "c"}]

    @pytest.mark.parametrize("cls", [Value1, NoneAlias])
    def test_invalid(self, cls: Any) -> None:
        with pytest.raises(ValueError) as exc_info:
            mr.dump_many(cls, [SimpleTypes(name="John", age=30)])
        assert exc_info.value.args == (f"{cls=} is invalid, actual type is {SimpleTypes}",)

    def test_union_invalid(self) -> None:
        cls: Any = Value1 | SimpleTypes
        with pytest.raises(ValueError) as exc_info:
            mr.dump_many(cls, [Value1(v1="a"), User(id=1, name="John", email="john@example.com")])
        assert exc_info.value.args == (f"cls={Value1 | SimpleTypes} is invalid, actual type is {User}",)

    def test_unsupported_union_member(self) -> None:
        cls: Any = Value1 | int
        with pytest.raises(ValueError) as exc_info:
            mr.dump_many(cls, [Value1(v1="a")])
        assert exc_info.value.args == (f"{int} is not a dataclass",)
