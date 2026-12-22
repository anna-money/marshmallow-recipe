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


class TestNukedUnionSubclassDump:
    @pytest.mark.parametrize("value", INVALID_CHILDREN)
    @pytest.mark.parametrize(
        ("value_type", "wrap", "errors"),
        [
            pytest.param(Child | Base, lambda x: x, [ERROR], id="field"),
            pytest.param(list[Child | Base], lambda x: [x], {0: [ERROR]}, id="item"),
            pytest.param(dict[str, Child | Base], lambda x: {"a": x}, {"a": {"value": [ERROR]}}, id="dict_value"),
        ],
    )
    def test_invalid_child_is_not_dumped_as_base(self, value_type: Any, wrap: Any, errors: Any, value: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(ValueOf[value_type], ValueOf[Any](value=wrap(value)))
        assert exc.value.messages == {"value": errors}

    @pytest.mark.parametrize("value", INVALID_CHILDREN)
    def test_invalid_child_is_not_dumped_as_base_at_root(self, value: Any) -> None:
        cls: Any = Child | Base
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(cls, value)
        assert exc.value.messages == [ERROR]

    @pytest.mark.parametrize(
        ("cls", "value", "expected"),
        [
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
