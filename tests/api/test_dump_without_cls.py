import dataclasses
import decimal
from typing import Any, Generic, NamedTuple, TypeVar
from unittest.mock import MagicMock

import pytest

import marshmallow_recipe as mr

from .conftest import (
    Address,
    Company,
    Department,
    GenericPair,
    GenericValue,
    NonGenericChildFromGenericParent,
    Person,
    Serializer,
    SimpleTypes,
    Value1,
    Value2,
    ValueOf,
    WithDecimal,
    WithOptional,
    WithSnakeCase,
    WithTwoGenericValues,
)

T = TypeVar("T")


@dataclasses.dataclass(kw_only=True)
class RegularGeneric[TValue]:
    value: TValue


@dataclasses.dataclass(kw_only=True)
class RegularTypeVarGeneric(Generic[T]):
    value: T


@dataclasses.dataclass(slots=True, kw_only=True)
class SlotsGeneric[TValue]:
    value: TValue


@dataclasses.dataclass(frozen=True, kw_only=True)
class FrozenGeneric[TValue]:
    value: TValue


@dataclasses.dataclass(kw_only=True)
class UnusedTypeVarGeneric[TValue]:
    value: int


@dataclasses.dataclass(kw_only=True)
class TypeVarTupleGeneric[*Ts]:
    value: int


@dataclasses.dataclass(kw_only=True)
class ParamSpecGeneric[**P]:
    value: int


@dataclasses.dataclass(kw_only=True)
class GenericChildOfGeneric[TValue](RegularGeneric[TValue]):
    extra: str


@dataclasses.dataclass(kw_only=True)
class ConcreteChildOfGeneric(RegularGeneric[int]):
    extra: str


@dataclasses.dataclass(kw_only=True)
class WithRegularGeneric:
    nested: RegularGeneric[int]


class UndecoratedChild(SimpleTypes):
    __slots__ = ()


class NamedTupleValue(NamedTuple):
    value: int


def _make_regular_generic[TValue](value: TValue) -> RegularGeneric[TValue]:
    return RegularGeneric[TValue](value=value)


@pytest.fixture
def skip_if_no_dump_without_cls(impl: Serializer) -> None:
    if not impl.supports_dump_without_cls:
        pytest.skip("cls required")  # ty: ignore[invalid-argument-type, too-many-positional-arguments]


@pytest.mark.usefixtures("skip_if_no_dump_without_cls")
class TestDumpWithoutClsDump:
    @pytest.mark.parametrize(
        ("obj", "expected"),
        [
            pytest.param(SimpleTypes(name="John", age=30), b'{"name":"John","age":30}', id="plain"),
            pytest.param(
                Company(
                    name="Acme",
                    department=Department(
                        name="R&D",
                        head=Person(
                            name="Jane", age=40, address=Address(street="Main St", city="London", zip_code="12345")
                        ),
                    ),
                ),
                b'{"name":"Acme","department":{"name":"R&D","head":{"name":"Jane","age":40,'
                b'"address":{"street":"Main St","city":"London","zip_code":"12345"}}}}',
                id="nested",
            ),
            pytest.param(Value2(v1="a", v2="b"), b'{"v1":"a","v2":"b"}', id="child"),
            pytest.param(UndecoratedChild(name="John", age=30), b'{"name":"John","age":30}', id="undecorated_child"),
            pytest.param(
                NonGenericChildFromGenericParent(t1="a", extra="b"),
                b'{"t1":"a","extra":"b"}',
                id="frozen_slots_concrete_child_of_generic",
            ),
            pytest.param(
                ConcreteChildOfGeneric(value=1, extra="a"), b'{"value":1,"extra":"a"}', id="concrete_child_of_generic"
            ),
            pytest.param(
                WithRegularGeneric(nested=RegularGeneric[int](value=1)), b'{"nested":{"value":1}}', id="generic_field"
            ),
            pytest.param(
                WithTwoGenericValues(int_value=GenericValue[int](value=1), str_value=GenericValue[str](value="a")),
                b'{"int_value":{"value":1},"str_value":{"value":"a"}}',
                id="frozen_slots_generic_fields",
            ),
        ],
    )
    def test_dataclass(self, impl: Serializer, obj: Any, expected: bytes) -> None:
        result = impl.dump_without_cls(obj)
        assert result == expected

    def test_naming_case(self, impl: Serializer) -> None:
        obj = WithSnakeCase(first_name="John", last_name="Doe", email_address="john@example.com")
        result = impl.dump_without_cls(obj, naming_case=mr.CAMEL_CASE)
        assert result == b'{"firstName":"John","lastName":"Doe","emailAddress":"john@example.com"}'

    def test_none_value_handling(self, impl: Serializer) -> None:
        obj = WithOptional(required="x")
        result = impl.dump_without_cls(obj, none_value_handling=mr.NoneValueHandling.INCLUDE)
        assert result == b'{"required":"x","optional_int":null,"optional_str":null}'

    def test_decimal_places(self, impl: Serializer) -> None:
        obj = WithDecimal(value=decimal.Decimal("1.234"))
        result = impl.dump_without_cls(obj, decimal_places=3)
        assert result == b'{"value":"1.234"}'

    @pytest.mark.parametrize(
        "obj",
        [
            pytest.param(RegularGeneric(value=1), id="regular"),
            pytest.param(RegularGeneric[int](value=1), id="regular_subscripted"),
            pytest.param(RegularTypeVarGeneric(value=1), id="regular_type_var"),
            pytest.param(RegularTypeVarGeneric[int](value=1), id="regular_type_var_subscripted"),
            pytest.param(SlotsGeneric(value=1), id="slots"),
            pytest.param(SlotsGeneric[int](value=1), id="slots_subscripted"),
            pytest.param(FrozenGeneric(value=1), id="frozen"),
            pytest.param(FrozenGeneric[int](value=1), id="frozen_subscripted"),
            pytest.param(ValueOf[int](value=1), id="frozen_slots_subscripted"),
            pytest.param(GenericPair[int, str](first=1, second="a"), id="two_parameters"),
            pytest.param(GenericChildOfGeneric[int](value=1, extra="a"), id="generic_child_of_generic"),
            pytest.param(UnusedTypeVarGeneric[int](value=1), id="unused_type_var"),
            pytest.param(TypeVarTupleGeneric[int, str](value=1), id="type_var_tuple"),
            pytest.param(ParamSpecGeneric[[int]](value=1), id="param_spec"),
        ],
    )
    def test_generic_dataclass(self, impl: Serializer, obj: Any) -> None:
        with pytest.raises(ValueError) as exc_info:
            impl.dump_without_cls(obj)
        assert exc_info.value.args == (f"Explicit cls required for unsubscripted type {type(obj)}",)

    def test_loaded_generic_dataclass(self, impl: Serializer) -> None:
        obj = impl.load(RegularGeneric[int], b'{"value":1}')
        with pytest.raises(ValueError) as exc_info:
            impl.dump_without_cls(obj)
        assert exc_info.value.args == (f"Explicit cls required for unsubscripted type {RegularGeneric}",)

    def test_loaded_nested_generic_dataclass(self, impl: Serializer) -> None:
        obj = impl.load(WithRegularGeneric, b'{"nested":{"value":1}}')
        with pytest.raises(ValueError) as exc_info:
            impl.dump_without_cls(obj.nested)
        assert exc_info.value.args == (f"Explicit cls required for unsubscripted type {RegularGeneric}",)

    @pytest.mark.parametrize(
        "obj",
        [
            pytest.param(42, id="int"),
            pytest.param("John", id="str"),
            pytest.param(None, id="none"),
            pytest.param([SimpleTypes(name="John", age=30)], id="list"),
            pytest.param({"name": "John", "age": 30}, id="dict"),
            pytest.param(SimpleTypes, id="class"),
            pytest.param(NamedTupleValue(value=1), id="named_tuple"),
            pytest.param(MagicMock(spec=SimpleTypes), id="mock"),
        ],
    )
    def test_not_dataclass(self, impl: Serializer, obj: Any) -> None:
        with pytest.raises(ValueError) as exc_info:
            impl.dump_without_cls(obj)
        assert exc_info.value.args == (f"{type(obj)} is not a dataclass",)

    def test_not_dataclass_after_dump_with_cls(self, impl: Serializer) -> None:
        if not impl.supports_root_non_dataclasses:
            pytest.skip("dataclass required")  # ty: ignore[invalid-argument-type, too-many-positional-arguments]
        assert impl.dump(int, 42) == b"42"
        with pytest.raises(ValueError) as exc_info:
            impl.dump_without_cls(42)
        assert exc_info.value.args == (f"{int} is not a dataclass",)


class TestDumpManyWithoutClsDump:
    def test_dataclass(self) -> None:
        result = mr.dump_many([SimpleTypes(name="John", age=30), SimpleTypes(name="Jane", age=40)])
        assert result == [{"name": "John", "age": 30}, {"name": "Jane", "age": 40}]

    def test_empty(self) -> None:
        assert mr.dump_many([]) == []

    def test_all_items_are_dumped_as_type_of_first(self) -> None:
        result = mr.dump_many([Value1(v1="a"), Value2(v1="b", v2="c")])
        assert result == [{"v1": "a"}, {"v1": "b"}]

    def test_generic_dataclass(self) -> None:
        with pytest.raises(ValueError) as exc_info:
            mr.dump_many([RegularGeneric[int](value=1)])
        assert exc_info.value.args == (f"Explicit cls required for unsubscripted type {RegularGeneric}",)

    def test_not_dataclass(self) -> None:
        with pytest.raises(ValueError) as exc_info:
            mr.dump_many([42])
        assert exc_info.value.args == (f"{int} is not a dataclass",)


class TestDumpWithClsDump:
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

    def test_none(self, impl: Serializer) -> None:
        if not impl.supports_root_non_dataclasses:
            pytest.skip("dataclass required")  # ty: ignore[invalid-argument-type, too-many-positional-arguments]
        cls: Any = int | None
        result = impl.dump(cls, None)
        assert result == b"null"
