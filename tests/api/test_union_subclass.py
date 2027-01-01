import dataclasses
from collections.abc import Iterator
from typing import Any, Protocol, runtime_checkable

import marshmallow
import pytest

import marshmallow_recipe as mr

from .conftest import Serializer, ValueOf


@dataclasses.dataclass(kw_only=True)
class Base:
    name: str


@dataclasses.dataclass(kw_only=True)
class Child(Base):
    x: int


@dataclasses.dataclass(kw_only=True)
class Grandchild(Child):
    z: int


@dataclasses.dataclass(kw_only=True)
class GrandchildWithDefault(Child):
    x: int = 0


@dataclasses.dataclass(kw_only=True)
class GrandchildWithStr(Child):
    x: str  # ty: ignore[incompatible-attribute-override]


@dataclasses.dataclass(kw_only=True)
class ChildOfGrandchildWithStr(GrandchildWithStr):
    pass


@dataclasses.dataclass(kw_only=True)
class GrandchildWithOptional(Child):
    x: int | None  # ty: ignore[incompatible-attribute-override]


@dataclasses.dataclass(kw_only=True)
class ChildOfTwoGrandchildren(Grandchild, GrandchildWithOptional):
    pass


@dataclasses.dataclass(kw_only=True)
class GenericBase[T]:
    value: T


@dataclasses.dataclass(kw_only=True)
class ConcreteChild(GenericBase[str]):
    extra: str


@dataclasses.dataclass(kw_only=True)
class GenericChild[T](Base):
    value: T


@dataclasses.dataclass(kw_only=True)
class FirstBase:
    first: int


@dataclasses.dataclass(kw_only=True)
class SecondBase:
    second: int


@dataclasses.dataclass(kw_only=True)
class ChildOfTwoBases(FirstBase, SecondBase):
    pass


@runtime_checkable
@dataclasses.dataclass(kw_only=True)
class GenericProtocol[T](Protocol):  # ty: ignore[invalid-dataclass]
    value: T


@dataclasses.dataclass(kw_only=True)
class ChildOfProtocol(GenericProtocol[str]):
    extra: str


@dataclasses.dataclass(kw_only=True)
class Page[T]:
    items: list[T]


@dataclasses.dataclass(kw_only=True)
class WithBaseFirst:
    value: Base | Child


@dataclasses.dataclass(kw_only=True)
class WithSameValueTwice:
    items: list[Child | GrandchildWithStr]
    featured: Base


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class WithBaseAnd[T]:
    base: Base
    value: T


type ChildOrInt = Child | int
type OptionalChild = Child | None


def build_untyped(cls: Any, **kwargs: Any) -> Any:
    return cls(**kwargs)


def build_child_without_attribute() -> Child:
    child = Child(name="a", x=1)
    del child.x
    return child


class LazyItems(list[Any]):
    __slots__ = ()

    def __iter__(self) -> Iterator[Any]:
        return (Base(name="b") if index % 2 else build_untyped(Child, name="a", x=None) for index in range(len(self)))


UNION_ERROR = "Value does not match any union variant"

BROKEN_CHILDREN = [
    pytest.param(build_untyped(Child, name="a", x=None), id="null"),
    pytest.param(build_untyped(Child, name="a", x="b"), id="invalid_value"),
    pytest.param(build_untyped(Grandchild, name="a", x=None, z=1), id="grandchild"),
    pytest.param(build_untyped(GrandchildWithDefault, name="a", x="b"), id="grandchild_with_redefined_field"),
    pytest.param(build_child_without_attribute(), id="without_attribute"),
]


class TestUnionSubclassDump:
    @pytest.mark.parametrize(
        ("value_type", "value", "expected"),
        [
            pytest.param(Child | Base, Child(name="a", x=1), b'{"value":{"name":"a","x":1}}', id="child_first"),
            pytest.param(Child | Base, Base(name="a"), b'{"value":{"name":"a"}}', id="base_last"),
            pytest.param(
                list[Child] | list[Base], [Base(name="a")], b'{"value":[{"name":"a"}]}', id="base_last_in_list"
            ),
            pytest.param(
                Child | GrandchildWithStr,
                GrandchildWithStr(name="a", x="b"),
                b'{"value":{"name":"a","x":"b"}}',
                id="child_with_other_field_type",
            ),
            pytest.param(
                Child | GrandchildWithStr,
                ChildOfGrandchildWithStr(name="a", x="b"),
                b'{"value":{"name":"a","x":"b"}}',
                id="unlisted_child_of_later_member",
            ),
            pytest.param(
                GenericBase[int] | GenericBase[str],
                GenericBase(value="a"),
                b'{"value":{"value":"a"}}',
                id="same_class_other_argument",
            ),
            pytest.param(
                list[GenericBase[int]] | list[GenericBase[str]],
                [GenericBase(value="a")],
                b'{"value":[{"value":"a"}]}',
                id="same_class_other_argument_in_list",
            ),
            pytest.param(
                GenericBase[int] | ConcreteChild,
                ConcreteChild(value="a", extra="b"),
                b'{"value":{"value":"a","extra":"b"}}',
                id="child_of_generic",
            ),
            pytest.param(
                GenericProtocol[int] | ChildOfProtocol,
                ChildOfProtocol(value="a", extra="b"),
                b'{"value":{"value":"a","extra":"b"}}',
                id="child_of_protocol",
            ),
            pytest.param(
                GenericProtocol[int] | GenericBase[str],
                GenericBase(value="a"),
                b'{"value":{"value":"a"}}',
                id="implementation_of_protocol",
            ),
            pytest.param(
                list[Child | GrandchildWithStr] | list[Base],
                [GrandchildWithStr(name="a", x="b"), Base(name="c")],
                b'{"value":[{"name":"a"},{"name":"c"}]}',
                id="retried_by_next_list",
            ),
            pytest.param(
                WithBaseAnd[Child] | WithBaseAnd[GrandchildWithStr],
                WithBaseAnd[Any](base=GrandchildWithStr(name="a", x="b"), value=GrandchildWithStr(name="a", x="b")),
                b'{"value":{"base":{"name":"a"},"value":{"name":"a","x":"b"}}}',
                id="equal_values",
            ),
        ],
    )
    def test_valid(self, impl: Serializer, value_type: Any, value: Any, expected: bytes) -> None:
        result = impl.dump(ValueOf[value_type], ValueOf[Any](value=value))
        assert result == expected

    def test_base_first(self, impl: Serializer) -> None:
        result = impl.dump(WithBaseFirst, WithBaseFirst(value=Child(name="a", x=1)))
        assert result == b'{"value":{"name":"a"}}'

    def test_same_value_twice(self, impl: Serializer) -> None:
        value = GrandchildWithStr(name="a", x="b")
        result = impl.dump(WithSameValueTwice, WithSameValueTwice(items=[value], featured=value))
        assert result == b'{"items":[{"name":"a","x":"b"}],"featured":{"name":"a"}}'

    def test_rejected_child_is_not_dumped_as_other_base(self, impl: Serializer) -> None:
        value = ChildOfTwoBases(first=None, second=1)  # ty: ignore[invalid-argument-type]
        with pytest.raises(marshmallow.ValidationError):
            impl.dump(ValueOf[FirstBase | SecondBase], ValueOf[Any](value=value))


class TestNukedUnionSubclassDump:
    @pytest.mark.parametrize("value", BROKEN_CHILDREN)
    @pytest.mark.parametrize(
        ("value_type", "wrap", "errors"),
        [
            pytest.param(Child | Base, lambda x: x, [UNION_ERROR], id="field"),
            pytest.param(Child | int | Base, lambda x: x, [UNION_ERROR], id="base_is_not_next"),
            pytest.param(ChildOrInt | Base, lambda x: x, [UNION_ERROR], id="alias"),
            pytest.param(
                list[Child | Base], lambda x: [Base(name="b"), x, Base(name="c")], {1: [UNION_ERROR]}, id="item"
            ),
            pytest.param(dict[str, Child | Base], lambda x: {"a": x}, {"a": {"value": [UNION_ERROR]}}, id="dict_value"),
            pytest.param(list[Child] | list[Base], lambda x: [Child(name="b", x=1), x], [UNION_ERROR], id="lists"),
            pytest.param(
                list[Child] | list[GrandchildWithStr | Base],
                lambda x: [GrandchildWithStr(name="b", x="c"), x],
                [UNION_ERROR],
                id="lists_with_another_rejected_item",
            ),
            pytest.param(dict[str, Child] | dict[str, Base], lambda x: {"a": x}, [UNION_ERROR], id="dicts"),
            pytest.param(Page[Child] | Page[Base], lambda x: Page(items=[x]), [UNION_ERROR], id="generics"),
            pytest.param(list[Child | int] | list[Base | int], lambda x: [x], [UNION_ERROR], id="nested_unions"),
        ],
    )
    def test_broken_child_is_not_dumped_as_base(self, value_type: Any, wrap: Any, errors: Any, value: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(ValueOf[value_type], ValueOf[Any](value=wrap(value)))
        assert exc.value.messages == {"value": errors}

    @pytest.mark.parametrize("value", BROKEN_CHILDREN)
    @pytest.mark.parametrize(
        ("cls", "wrap"),
        [
            pytest.param(Child | Base, lambda x: x, id="union"),
            pytest.param(ChildOrInt | Base, lambda x: x, id="alias"),
            pytest.param(OptionalChild | Base, lambda x: x, id="optional_alias"),
            pytest.param(list[Child] | list[Base], lambda x: [x], id="lists"),
            pytest.param(tuple[Child, ...] | tuple[Base, ...], lambda x: (x,), id="tuples"),
            pytest.param(dict[str, Child] | dict[str, Base], lambda x: {"a": x}, id="dicts"),
            pytest.param(list[Child | int] | list[Base | int], lambda x: [x], id="nested_unions"),
        ],
    )
    def test_broken_child_is_not_dumped_as_base_at_root(self, cls: Any, wrap: Any, value: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(cls, wrap(value))
        assert exc.value.messages == [UNION_ERROR]

    @pytest.mark.parametrize("value", [None, "b"])
    def test_broken_generic_child_is_not_dumped_as_base(self, value: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(ValueOf[GenericChild[int] | Base], ValueOf[Any](value=GenericChild(name="a", value=value)))
        assert exc.value.messages == {"value": [UNION_ERROR]}

    def test_broken_child_is_not_dumped_as_protocol(self) -> None:
        value = build_untyped(ChildOfProtocol, value="a", extra=None)
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(ValueOf[ChildOfProtocol | GenericProtocol[str]], ValueOf[Any](value=value))
        assert exc.value.messages == {"value": [UNION_ERROR]}

    def test_broken_child_is_not_dumped_as_sibling_of_last_rejecting_class(self) -> None:
        value = build_untyped(ChildOfTwoGrandchildren, name="a", x=None, z=1)
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(ValueOf[Child | Grandchild | GrandchildWithOptional], ValueOf[Any](value=value))
        assert exc.value.messages == {"value": [UNION_ERROR]}

    def test_broken_child_does_not_affect_other_items(self) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(ValueOf[list[Child | Base]], ValueOf[Any](value=LazyItems(range(200))))
        assert exc.value.messages == {"value": {index: [UNION_ERROR] for index in range(0, 200, 2)}}

    @pytest.mark.parametrize(
        ("cls", "value", "expected"),
        [
            pytest.param(OptionalChild | Base, None, None, id="optional_alias"),
            pytest.param(ChildOrInt | Base, 1, 1, id="alias"),
            pytest.param(Child | Base, Child(name="a", x=1), {"name": "a", "x": 1}, id="child_first"),
            pytest.param(Base | Child, Child(name="a", x=1), {"name": "a"}, id="base_first"),
            pytest.param(GenericBase[int] | GenericBase[str], GenericBase(value="a"), {"value": "a"}, id="same_class"),
            pytest.param(
                GenericProtocol[int] | GenericProtocol[str], GenericBase(value="a"), {"value": "a"}, id="same_protocol"
            ),
        ],
    )
    def test_valid_at_root(self, cls: Any, value: Any, expected: Any) -> None:
        assert mr.nuked.dump(cls, value) == expected
