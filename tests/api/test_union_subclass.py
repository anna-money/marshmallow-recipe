import dataclasses
from typing import Any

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
    y: int


@dataclasses.dataclass(kw_only=True)
class Grandchild(Child):
    z: int


@dataclasses.dataclass(kw_only=True)
class GenericBase[T]:
    value: T


@dataclasses.dataclass(kw_only=True)
class ConcreteChild(GenericBase[str]):
    extra: str


@dataclasses.dataclass(kw_only=True)
class FirstBase:
    first: int


@dataclasses.dataclass(kw_only=True)
class SecondBase:
    second: int


@dataclasses.dataclass(kw_only=True)
class ChildOfTwoBases(FirstBase, SecondBase):
    pass


type ChildOrInt = Child | int
type OptionalChild = Child | None


@dataclasses.dataclass(kw_only=True)
class WithBaseFirst:
    value: Base | Child


INVALID_CHILDREN = [
    pytest.param(Child(name="a", x=None, y=1), id="null"),  # ty: ignore[invalid-argument-type]
    pytest.param(Child(name="a", x="b", y=1), id="invalid_value"),  # ty: ignore[invalid-argument-type]
    pytest.param(Grandchild(name="a", x=None, y=1, z=2), id="grandchild"),  # ty: ignore[invalid-argument-type]
]
ERROR = "Value does not match any union variant"


class TestUnionSubclassDump:
    @pytest.mark.parametrize(
        ("value_type", "value", "expected"),
        [
            pytest.param(
                Child | Base, Child(name="a", x=1, y=2), b'{"value":{"name":"a","x":1,"y":2}}', id="child_first"
            ),
            pytest.param(Child | Base, Base(name="a"), b'{"value":{"name":"a"}}', id="base_last"),
            pytest.param(
                GenericBase[int] | GenericBase[str],
                GenericBase(value="a"),
                b'{"value":{"value":"a"}}',
                id="same_class_other_arguments",
            ),
            pytest.param(
                GenericBase[int] | ConcreteChild,
                ConcreteChild(value="a", extra="b"),
                b'{"value":{"value":"a","extra":"b"}}',
                id="child_after_base",
            ),
        ],
    )
    def test_valid(self, impl: Serializer, value_type: Any, value: Any, expected: bytes) -> None:
        result = impl.dump(ValueOf[value_type], ValueOf[Any](value=value))
        assert result == expected

    def test_base_first(self, impl: Serializer) -> None:
        result = impl.dump(WithBaseFirst, WithBaseFirst(value=Child(name="a", x=1, y=2)))
        assert result == b'{"value":{"name":"a"}}'

    def test_rejected_child_is_not_dumped_as_other_base(self, impl: Serializer) -> None:
        value = ChildOfTwoBases(first=None, second=1)  # ty: ignore[invalid-argument-type]
        with pytest.raises(marshmallow.ValidationError):
            impl.dump(ValueOf[FirstBase | SecondBase], ValueOf[Any](value=value))


class TestNukedUnionSubclassDump:
    @pytest.mark.parametrize("value", INVALID_CHILDREN)
    @pytest.mark.parametrize(
        ("value_type", "wrap", "errors"),
        [
            pytest.param(Child | Base, lambda x: x, [ERROR], id="field"),
            pytest.param(Child | int | Base, lambda x: x, [ERROR], id="base_is_not_next"),
            pytest.param(ChildOrInt | Base, lambda x: x, [ERROR], id="alias"),
            pytest.param(list[Child | Base], lambda x: [x], {0: [ERROR]}, id="item"),
            pytest.param(dict[str, Child | Base], lambda x: {"a": x}, {"a": {"value": [ERROR]}}, id="dict_value"),
        ],
    )
    def test_invalid_child_is_not_dumped_as_base(self, value_type: Any, wrap: Any, errors: Any, value: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(ValueOf[value_type], ValueOf[Any](value=wrap(value)))
        assert exc.value.messages == {"value": errors}

    @pytest.mark.parametrize("value", INVALID_CHILDREN)
    @pytest.mark.parametrize("cls", [Child | Base, ChildOrInt | Base, OptionalChild | Base], ids=str)
    def test_invalid_child_is_not_dumped_as_base_at_root(self, cls: Any, value: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(cls, value)
        assert exc.value.messages == [ERROR]

    def test_invalid_child_is_not_dumped_as_generic_base(self) -> None:
        value = ConcreteChild(value="a", extra=1)  # ty: ignore[invalid-argument-type]
        with pytest.raises(marshmallow.ValidationError):
            mr.nuked.dump(ValueOf[ConcreteChild | GenericBase[str]], ValueOf[Any](value=value))

    @pytest.mark.parametrize(
        ("cls", "value", "expected"),
        [
            pytest.param(OptionalChild | Base, None, None, id="optional_alias"),
            pytest.param(ChildOrInt | Base, 1, 1, id="alias"),
            pytest.param(Child | Base, Child(name="a", x=1, y=2), {"name": "a", "x": 1, "y": 2}, id="child_first"),
            pytest.param(Base | Child, Child(name="a", x=1, y=2), {"name": "a"}, id="base_first"),
            pytest.param(GenericBase[int] | GenericBase[str], GenericBase(value="a"), {"value": "a"}, id="same_class"),
            pytest.param(
                GenericBase[int] | ConcreteChild,
                ConcreteChild(value="a", extra="b"),
                {"value": "a", "extra": "b"},
                id="child_after_base",
            ),
        ],
    )
    def test_valid_at_root(self, cls: Any, value: Any, expected: Any) -> None:
        assert mr.nuked.dump(cls, value) == expected
