import dataclasses
from collections.abc import Iterable
from typing import Annotated, Any, Generic, NewType, TypeVar, Union

import pytest

from marshmallow_recipe.generics import (
    TypeVarMap,
    build_subscripted_type,
    get_class_type_var_map,
    get_dump_type,
    get_fields_class_map,
    get_fields_type_map,
)

T = TypeVar("T")
T1 = TypeVar("T1")
T2 = TypeVar("T2")
T3 = TypeVar("T3")
TItem = TypeVar("TItem")


@dataclasses.dataclass()
class OtherType:
    pass


@dataclasses.dataclass()
class NonGeneric:
    pass


@dataclasses.dataclass()
class NonGenericChild(NonGeneric):
    pass


@dataclasses.dataclass()
class RegularGeneric(Generic[T]):
    pass


@dataclasses.dataclass()
class ConcreteChild(RegularGeneric[int]):
    pass


@dataclasses.dataclass(frozen=True)
class FrozenGeneric(Generic[T]):
    pass


def make_regular_generic[TValue](_: type[TValue]) -> RegularGeneric[TValue]:
    return RegularGeneric[TValue]()


type NonGenericAlias = NonGeneric
type RegularGenericAlias = RegularGeneric[int]
NonGenericNewType = NewType("NonGenericNewType", NonGeneric)


def type_vars(type_var_map: dict[Any, Any]) -> set[Any]:
    return set(type_var_map.values())


@pytest.mark.parametrize(
    "data, cls, expected",
    [
        (1, int, int),
        (NonGeneric(), None, NonGeneric),
        (NonGeneric(), NonGeneric, NonGeneric),
        (NonGeneric(), NonGenericAlias, NonGeneric),
        (NonGenericChild(), None, NonGenericChild),
        (NonGenericChild(), NonGenericChild, NonGenericChild),
        (NonGenericChild(), NonGeneric, NonGeneric),
        (NonGenericChild(), NonGenericAlias, NonGeneric),
        (ConcreteChild(), None, ConcreteChild),
        (ConcreteChild(), ConcreteChild, ConcreteChild),
        (ConcreteChild(), RegularGeneric[int], RegularGeneric[int]),
        (RegularGeneric(), RegularGeneric[int], RegularGeneric[int]),
        (RegularGeneric(), RegularGenericAlias, RegularGeneric[int]),
        (RegularGeneric[int](), RegularGeneric[int], RegularGeneric[int]),
        (RegularGeneric[int](), RegularGeneric[str], RegularGeneric[str]),
        (make_regular_generic(int), RegularGeneric[int], RegularGeneric[int]),
        (FrozenGeneric(), FrozenGeneric[int], FrozenGeneric[int]),
        (FrozenGeneric(), FrozenGeneric[list], FrozenGeneric[list]),
        (FrozenGeneric(), FrozenGeneric[dict], FrozenGeneric[dict]),
        (FrozenGeneric(), FrozenGeneric[FrozenGeneric[str]], FrozenGeneric[FrozenGeneric[str]]),
        (FrozenGeneric[int](), FrozenGeneric[str], FrozenGeneric[str]),
    ],
)
def test_get_dump_type(data: Any, cls: Any, expected: Any) -> None:
    assert get_dump_type(cls, data) == expected


@pytest.mark.parametrize(
    "data, cls, error",
    [
        (1, None, f"{int} is not a dataclass"),
        (None, None, f"{type(None)} is not a dataclass"),
        (NonGeneric, None, f"{type} is not a dataclass"),
        (1, OtherType, f"cls={OtherType} is invalid, actual type is {int}"),
        (NonGeneric(), OtherType, f"cls={OtherType} is invalid, actual type is {NonGeneric}"),
        (NonGeneric(), NonGenericChild, f"cls={NonGenericChild} is invalid, actual type is {NonGeneric}"),
        (
            NonGeneric(),
            Annotated[NonGeneric, 1],
            f"cls={Annotated[NonGeneric, 1]} is invalid, actual type is {NonGeneric}",
        ),
        (NonGeneric(), NonGenericNewType, f"cls={NonGenericNewType} is invalid, actual type is {NonGeneric}"),
        (NonGeneric(), Any, f"cls={Any} is invalid, actual type is {NonGeneric}"),
        (ConcreteChild(), RegularGeneric, f"cls={RegularGeneric} is not subscripted version of {ConcreteChild}"),
        (RegularGeneric(), None, f"Explicit cls required for unsubscripted type {RegularGeneric}"),
        (RegularGeneric[int](), None, f"Explicit cls required for unsubscripted type {RegularGeneric}"),
        (RegularGeneric[int](), OtherType, f"cls={OtherType} is invalid, actual type is {RegularGeneric}"),
        (RegularGeneric(), RegularGeneric, f"cls={RegularGeneric} is not subscripted version of {RegularGeneric}"),
        (RegularGeneric[int](), RegularGeneric, f"cls={RegularGeneric} is not subscripted version of {RegularGeneric}"),
        (FrozenGeneric[int](), None, f"Explicit cls required for unsubscripted type {FrozenGeneric}"),
        (FrozenGeneric(), FrozenGeneric, f"cls={FrozenGeneric} is not subscripted version of {FrozenGeneric}"),
        (
            FrozenGeneric(),
            FrozenGeneric[FrozenGeneric],
            f"cls={FrozenGeneric[FrozenGeneric]} is not subscripted version of {FrozenGeneric}",
        ),
        (FrozenGeneric(), OtherType, f"cls={OtherType} is invalid, actual type is {FrozenGeneric}"),
    ],
)
def test_get_dump_type_invalid(data: Any, cls: Any, error: str) -> None:
    with pytest.raises(ValueError) as exc_info:
        get_dump_type(cls, data)
    assert exc_info.value.args == (error,)


def test_get_fields_type_map_with_field_override() -> None:
    @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
    class Value1:
        v1: str

    @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
    class Value2(Value1):
        v2: str

    TValueBound = TypeVar("TValueBound", bound=Value1)

    @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
    class Container1(Generic[TItem]):
        value: Value1
        iterable: Iterable[TItem]

    @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
    class Container2(Generic[TValueBound, TItem], Container1[TItem]):
        value: TValueBound
        iterable: set[TItem]

    actual = get_fields_type_map(Container2[Value2, int])
    assert actual == {"value": Value2, "iterable": set[int]}


def test_get_fields_type_map_non_generic() -> None:
    @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
    class Value1:
        v1: int

    @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
    class Value2(Value1):
        v2: bool

    actual = get_fields_type_map(Value2)
    assert actual == {"v1": int, "v2": bool}


def test_get_fields_type_map_generic_inheritance() -> None:
    @dataclasses.dataclass()
    class NonGeneric:
        v: bool

    @dataclasses.dataclass()
    class Value1(Generic[T]):
        v1: T

    @dataclasses.dataclass()
    class Value2(Value1[int], NonGeneric):
        v2: float

    actual = get_fields_type_map(Value2)
    assert actual == {"v": bool, "v1": int, "v2": float}


def test_get_fields_type_map_non_dataclass() -> None:
    with pytest.raises(ValueError) as e:
        get_fields_type_map(list[int])
    assert e.value.args[0] == "<class 'list'> is not a dataclass"


def test_get_fields_type_map_not_subscripted() -> None:
    @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
    class Xxx(Generic[T]):
        xxx: T

    with pytest.raises(Exception) as e:
        get_fields_type_map(Xxx)

    assert e.value.args[0] == (
        "Expected subscripted generic, but got unsubscripted "
        "<class 'tests.test_generics.test_get_fields_type_map_not_subscripted.<locals>.Xxx'>"
    )


def test_get_fields_type_map_for_subscripted() -> None:
    @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
    class Xxx(Generic[T]):
        xxx: T

    actual = get_fields_type_map(Xxx[str])
    assert actual == {"xxx": str}


def test_get_fields_class_map() -> None:
    @dataclasses.dataclass()
    class Base1(Generic[T]):
        a: str
        b: str
        c: str

    @dataclasses.dataclass()
    class Base2(Base1[int]):
        a: str
        b: str
        d: str
        e: str

    @dataclasses.dataclass()
    class BaseG:
        f: str
        g: str

    @dataclasses.dataclass()
    class Base3(Base2, BaseG):
        a: str
        d: str
        f: str
        h: str

    actual = get_fields_class_map(Base3)
    assert actual == {"a": Base3, "b": Base2, "c": Base1, "d": Base3, "e": Base2, "f": Base3, "g": BaseG, "h": Base3}


def test_get_class_type_var_map_with_inheritance() -> None:
    @dataclasses.dataclass()
    class NonGeneric:
        pass

    @dataclasses.dataclass()
    class Aaa(Generic[T1, T2]):
        pass

    @dataclasses.dataclass()
    class Bbb(Generic[T1], Aaa[int, T1]):
        pass

    @dataclasses.dataclass()
    class Ccc(Generic[T3]):
        pass

    @dataclasses.dataclass()
    class Ddd(Generic[T1, T2, T3], Bbb[T2], Ccc[T1], NonGeneric):
        pass

    actual = get_class_type_var_map(Ddd[bool, str, float])
    assert len(actual) == 4
    assert type_vars(actual[Aaa]) == {int, str}
    assert type_vars(actual[Bbb]) == {str}
    assert type_vars(actual[Ccc]) == {bool}
    assert type_vars(actual[Ddd]) == {bool, float, str}


def test_get_class_type_var_map_with_incompatible_inheritance() -> None:
    @dataclasses.dataclass()
    class Aaa(Generic[T]):
        pass

    @dataclasses.dataclass()
    class Bbb(Aaa[int]):
        pass

    @dataclasses.dataclass()
    class Ccc(Bbb, Aaa[str]):  # ty: ignore[invalid-generic-class]
        pass

    with pytest.raises(ValueError, match="Incompatible Base class") as e:
        get_class_type_var_map(Ccc)
    assert "<locals>.Aaa'> with generic args {~T: <class 'int'>} and {~T: <class 'str'>}" in e.value.args[0]


def test_get_class_type_var_map_with_duplicated_generic_inheritance() -> None:
    @dataclasses.dataclass()
    class NonGeneric:
        pass

    @dataclasses.dataclass()
    class Aaa(Generic[T]):
        pass

    @dataclasses.dataclass()
    class Bbb(Aaa[int], NonGeneric):
        pass

    @dataclasses.dataclass()
    class Ccc(Bbb, Aaa[int], NonGeneric):
        pass

    actual = get_class_type_var_map(Ccc)
    assert len(actual) == 1
    assert Aaa in actual
    assert type_vars(actual[Aaa]) == {int}


def test_get_class_type_var_map_with_nesting() -> None:
    @dataclasses.dataclass()
    class Aaa(Generic[T1, T2]):
        pass

    @dataclasses.dataclass()
    class Bbb(Generic[T1]):
        pass

    @dataclasses.dataclass()
    class Ccc(Generic[T1, T2, T3], Aaa[Bbb[list[Annotated[Bbb[T2], "xxx"]]], T1 | None]):
        pass

    actual = get_class_type_var_map(Ccc[bool, str, float])
    assert len(actual) == 2
    assert Aaa in actual and Ccc in actual
    assert len(actual[Aaa]) == 2

    assert type_vars(actual[Aaa]) == {Bbb[list[Annotated[Bbb[str], "xxx"]]], bool | None}
    assert type_vars(actual[Ccc]) == {bool, float, str}


class Xxx(Generic[T1, T2]):
    pass


class Zzz(Generic[T1]):
    pass


TInt = TypeVar("TInt")
TIntNone = TypeVar("TIntNone")
TStr = TypeVar("TStr")
TList = TypeVar("TList")
TDictIntTStr = TypeVar("TDictIntTStr")

GENERIC_MAP: TypeVarMap = {TInt: int, TIntNone: int | None, TStr: str, TList: list, TDictIntTStr: dict[int, TStr]}


@pytest.mark.parametrize(
    "t, expected",
    [
        (TIntNone, int | None),
        (list[TInt], list[int]),
        (list[TIntNone], list[int | None]),
        (list[TStr], list[str]),
        (dict[TStr, TInt], dict[str, int]),
        (dict[TStr, list[TInt]], dict[str, list[int]]),
        (TInt | None, int | None),
        (bool | None, bool | None),
        (Union[TInt, float, bool, TStr], int | float | bool | str),
        (TInt | float | bool | TStr, int | float | bool | str),
        (list[TInt | None], list[int | None]),
        (list[TList], list[list[Any]]),
        (dict[TInt, TDictIntTStr], dict[int, dict[int, str]]),
        (Annotated[TStr, "qwe", 123, None], Annotated[str, "qwe", 123, None]),
        (Annotated[list[TStr], "qwe", 123, None], Annotated[list[str], "qwe", 123, None]),
        (list[Annotated[list[TInt], "asd", "zxc"]], list[Annotated[list[int], "asd", "zxc"]]),
        (Xxx[list[TInt], Zzz[TStr]], Xxx[list[int], Zzz[str]]),
    ],
)
def test_build_subscripted_type(t: type, expected: type) -> None:
    actual = build_subscripted_type(t, GENERIC_MAP)
    assert actual == expected
