import abc
import dataclasses
import datetime
import decimal
from typing import Annotated, Any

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
class GenericChild[T](Base):
    value: T
    count: int


@dataclasses.dataclass(kw_only=True)
class ChildWithUnresolvedAnnotation[T](GenericBase[T]):
    extra: "Unresolved | None" = None  # noqa: F821  # ty: ignore[unresolved-reference]


@dataclasses.dataclass(kw_only=True)
class ChildWithInvalidAnnotation[T](GenericBase[T]):
    extra: "mr.Unknown | None" = None  # ty: ignore[missing-attribute]


@dataclasses.dataclass(kw_only=True)
class ChildOfUnsubscriptedBase(GenericBase):
    pass


@dataclasses.dataclass(kw_only=True)
class GenericChildOfUnsubscriptedBase[T](GenericBase):
    extra: T


@dataclasses.dataclass(kw_only=True)
class IntChild(GenericBase[int]):
    pass


@dataclasses.dataclass(kw_only=True)
class DiamondChild[T](IntChild, GenericBase[T]):  # ty: ignore[invalid-generic-class]
    pass


@mr.options(none_value_handling=mr.NoneValueHandling.INCLUDE)
@dataclasses.dataclass(kw_only=True)
class ChildWithNoneIncluded(Child):
    pass


@dataclasses.dataclass(kw_only=True)
class ConcreteGenericChild(GenericChild[int]):
    pass


@mr.options(title="Titled")
@dataclasses.dataclass(kw_only=True)
class TitledGrandchild(Child):
    pass


@dataclasses.dataclass(kw_only=True)
class ChildWithValidator(Base):
    x: "Annotated[int, mr.meta(validate=lambda x: x > 0)]"


@dataclasses.dataclass(kw_only=True)
class GrandchildWithValidator(ChildWithValidator):
    pass


@mr.options(decimal_places=2)
@dataclasses.dataclass(kw_only=True)
class Price(Base):
    amount: decimal.Decimal
    count: int = 0


@mr.options(decimal_places=4)
@dataclasses.dataclass(kw_only=True)
class PrecisePrice(Price):
    pass


@mr.options(none_value_handling=mr.NoneValueHandling.INCLUDE)
@dataclasses.dataclass(kw_only=True)
class WithNoneIncluded:
    x: int = 0


@mr.options(none_value_handling=mr.NoneValueHandling.IGNORE)
@dataclasses.dataclass(kw_only=True)
class WithNoneIgnored(WithNoneIncluded):
    pass


@dataclasses.dataclass(kw_only=True)
class Pair[K, V](Base):
    pairs: dict[K, list[V]]


@dataclasses.dataclass(kw_only=True)
class IntPair[V](Pair[int, V]):
    pass


class UndecoratedChild(Base):
    name: int  # ty: ignore[incompatible-attribute-override]


@dataclasses.dataclass(kw_only=True)
class ChildWithOtherFieldType(Base):
    name: int  # ty: ignore[incompatible-attribute-override]


@dataclasses.dataclass(kw_only=True)
class FirstBase:
    first: int


@dataclasses.dataclass(kw_only=True)
class SecondBase:
    second: int


@dataclasses.dataclass(kw_only=True)
class ChildOfTwoBases(FirstBase, SecondBase):
    pass


@dataclasses.dataclass(kw_only=True)
class VirtualBase(abc.ABC):
    name: int


VirtualBase.register(Base)


@dataclasses.dataclass(kw_only=True)
class Page[T]:
    items: list[T]


@dataclasses.dataclass(kw_only=True)
class WithSameValueTwice[T]:
    base: Base
    child: GenericChild[T]


type ChildOrInt = Child | int
type OptionalChild = Child | None


@dataclasses.dataclass(kw_only=True)
class WithBaseFirst:
    value: Base | Child


def build_untyped(cls: Any, **kwargs: Any) -> Any:
    return cls(**kwargs)


def build_child_without_attribute() -> Child:
    child = Child(name="a", x=1, y=1)
    del child.x
    return child


GENERIC_CHILD = GenericChild(name="a", value="b", count=1)
REQUIRED_ERROR = "Missing data for required field."

BROKEN_CHILDREN = [
    pytest.param(build_untyped(Child, name="a", x=None, y=1), {"x": [REQUIRED_ERROR]}, id="null"),
    pytest.param(build_untyped(Child, name="a", x="b", y=1), {"x": ["Not a valid integer."]}, id="invalid_value"),
    pytest.param(build_untyped(Grandchild, name="a", x=None, y=1, z=2), {"x": [REQUIRED_ERROR]}, id="grandchild"),
    pytest.param(build_untyped(TitledGrandchild, name="a", x=None, y=1), {"x": [REQUIRED_ERROR]}, id="with_options"),
    pytest.param(
        build_untyped(ChildWithNoneIncluded, name="a", x=None, y=1), {"x": [REQUIRED_ERROR]}, id="with_none_included"
    ),
    pytest.param(
        build_child_without_attribute(), ["AttributeError: 'Child' object has no attribute 'x'"], id="without_attribute"
    ),
]


class TestUnionSubclassDump:
    @pytest.mark.parametrize(
        ("value_type", "value", "expected"),
        [
            pytest.param(
                Child | Base, Child(name="a", x=1, y=2), b'{"value":{"name":"a","x":1,"y":2}}', id="child_first"
            ),
            pytest.param(Child | Base, Base(name="a"), b'{"value":{"name":"a"}}', id="base_last"),
            pytest.param(
                list[Child] | list[Base], [Base(name="a")], b'{"value":[{"name":"a"}]}', id="base_last_in_list"
            ),
            pytest.param(
                GenericBase[int] | GenericBase[str],
                GenericBase(value="a"),
                b'{"value":{"value":"a"}}',
                id="same_class_other_arguments",
            ),
            pytest.param(
                list[GenericBase[int]] | list[GenericBase[str]],
                [GenericBase(value="a")],
                b'{"value":[{"value":"a"}]}',
                id="same_class_other_arguments_in_list",
            ),
            pytest.param(
                GenericBase[int] | ConcreteChild,
                ConcreteChild(value="a", extra="b"),
                b'{"value":{"value":"a","extra":"b"}}',
                id="child_after_base",
            ),
            pytest.param(GenericChild[int] | Base, GENERIC_CHILD, b'{"value":{"name":"a"}}', id="other_argument"),
            pytest.param(
                list[GenericChild[int]] | list[Base],
                [GENERIC_CHILD],
                b'{"value":[{"name":"a"}]}',
                id="other_argument_in_list",
            ),
            pytest.param(
                WithSameValueTwice[int] | WithSameValueTwice[str],
                WithSameValueTwice(base=GENERIC_CHILD, child=GENERIC_CHILD),
                b'{"value":{"base":{"name":"a"},"child":{"name":"a","value":"b","count":1}}}',
                id="same_value_twice",
            ),
            pytest.param(
                Base | ChildWithOtherFieldType,
                ChildWithOtherFieldType(name=1),
                b'{"value":{"name":1}}',
                id="child_with_other_field_type",
            ),
            pytest.param(
                Price | PrecisePrice,
                PrecisePrice(name="a", amount=decimal.Decimal("1.2345")),
                b'{"value":{"name":"a","amount":"1.2345","count":0}}',
                id="child_with_other_decimal_places",
            ),
            pytest.param(
                Pair[int, int] | Pair[int, str],
                Pair(name="a", pairs={1: ["b"]}),
                b'{"value":{"name":"a","pairs":{"1":["b"]}}}',
                id="same_class_other_second_argument",
            ),
            pytest.param(
                Pair[int, int] | IntPair[str],
                IntPair(name="a", pairs={1: ["b"]}),
                b'{"value":{"name":"a","pairs":{"1":["b"]}}}',
                id="partly_bound_child",
            ),
            pytest.param(
                GenericBase[int] | GenericBase[str],
                ChildWithUnresolvedAnnotation(value="a"),
                b'{"value":{"value":"a"}}',
                id="child_with_unresolved_annotation",
            ),
            pytest.param(
                GenericBase[int] | GenericBase[str],
                ChildWithInvalidAnnotation(value="a"),
                b'{"value":{"value":"a"}}',
                id="child_with_invalid_annotation",
            ),
            pytest.param(
                GenericBase[int] | GenericBase[str],
                GenericChildOfUnsubscriptedBase(value="a", extra=1),
                b'{"value":{"value":"a"}}',
                id="generic_child_of_unsubscripted_base",
            ),
            pytest.param(
                GenericBase[str] | DiamondChild[int], DiamondChild(value=1), b'{"value":{"value":1}}', id="diamond"
            ),
            pytest.param(
                GenericBase[int] | GenericBase[str],
                ChildOfUnsubscriptedBase(value="a"),
                b'{"value":{"value":"a"}}',
                id="child_of_unsubscripted_base",
            ),
            pytest.param(
                Base | UndecoratedChild,
                build_untyped(UndecoratedChild, name=1),
                b'{"value":{"name":1}}',
                id="undecorated_child",
            ),
            pytest.param(VirtualBase | Base, Base(name="a"), b'{"value":{"name":"a"}}', id="virtual_base"),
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
    @pytest.mark.parametrize(("value", "error"), BROKEN_CHILDREN)
    @pytest.mark.parametrize(
        ("value_type", "wrap", "wrap_error"),
        [
            pytest.param(Child | Base, lambda x: x, lambda e: e, id="field"),
            pytest.param(Child | int | Base, lambda x: x, lambda e: e, id="base_is_not_next"),
            pytest.param(ChildOrInt | Base, lambda x: x, lambda e: e, id="alias"),
            pytest.param(
                list[Child | Base], lambda x: [Base(name="b"), x, Base(name="c")], lambda e: {1: e}, id="item"
            ),
            pytest.param(dict[str, Child | Base], lambda x: {"a": x}, lambda e: {"a": {"value": e}}, id="dict_value"),
            pytest.param(list[Child] | list[Base], lambda x: [x, x], lambda e: {0: e, 1: e}, id="lists"),
            pytest.param(
                dict[str, Child] | dict[str, Base], lambda x: {"a": x}, lambda e: {"a": {"value": e}}, id="dicts"
            ),
            pytest.param(
                Page[Child] | Page[Base], lambda x: Page(items=[x]), lambda e: {"items": {0: e}}, id="generics"
            ),
            pytest.param(
                list[list[Child]] | list[list[Base]], lambda x: [[], [x]], lambda e: {1: {0: e}}, id="nested_lists"
            ),
        ],
    )
    def test_broken_child_is_not_dumped_as_base(
        self, value_type: Any, wrap: Any, wrap_error: Any, value: Any, error: Any
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(ValueOf[value_type], ValueOf[Any](value=wrap(value)))
        assert exc.value.messages == {"value": wrap_error(error)}

    @pytest.mark.parametrize(("value", "error"), BROKEN_CHILDREN)
    @pytest.mark.parametrize(
        ("cls", "wrap", "wrap_error"),
        [
            pytest.param(Child | Base, lambda x: x, lambda e: e, id="union"),
            pytest.param(ChildOrInt | Base, lambda x: x, lambda e: e, id="alias"),
            pytest.param(OptionalChild | Base, lambda x: x, lambda e: e, id="optional_alias"),
            pytest.param(list[Child] | list[Base], lambda x: [x], lambda e: {0: e}, id="lists"),
        ],
    )
    def test_broken_child_is_not_dumped_as_base_at_root(
        self, cls: Any, wrap: Any, wrap_error: Any, value: Any, error: Any
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(cls, wrap(value))
        assert exc.value.messages == wrap_error(error)

    @pytest.mark.parametrize(
        ("value_type", "value", "errors"),
        [
            pytest.param(
                ConcreteChild | GenericBase[str],
                build_untyped(ConcreteChild, value="a", extra=1),
                {"extra": ["Not a valid string."]},
                id="own_field",
            ),
            pytest.param(
                ConcreteChild | GenericBase[float],
                build_untyped(ConcreteChild, value=1.5, extra="a"),
                {"value": ["Not a valid string."]},
                id="field_of_generic_base",
            ),
            pytest.param(
                GenericChild[int] | Base,
                build_untyped(GenericChild, name="a", value=1, count=None),
                {"count": [REQUIRED_ERROR]},
                id="field_without_type_variable",
            ),
            pytest.param(
                GenericChild[int] | Base,
                build_untyped(ConcreteGenericChild, name="a", value="b", count=1),
                {"value": ["Not a valid integer."]},
                id="concrete_child_of_generic",
            ),
            pytest.param(
                Price | Base,
                build_untyped(PrecisePrice, name="a", amount=decimal.Decimal("1"), count="b"),
                {"count": ["Not a valid integer."]},
                id="child_with_other_decimal_places",
            ),
        ],
    )
    def test_broken_generic_child_is_not_dumped_as_base(self, value_type: Any, value: Any, errors: Any) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(ValueOf[value_type], ValueOf[Any](value=value))
        assert exc.value.messages == {"value": errors}

    def test_decimal_places_of_call(self) -> None:
        cls: Any = Price | Base
        value = PrecisePrice(name="a", amount=decimal.Decimal("1.2345"))
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(cls, value, decimal_places=2)
        assert exc.value.messages == {"amount": ["Not a valid number."]}

    def test_valid_neighbour_does_not_hide_broken_child(self) -> None:
        cls: Any = list[Child | int] | list[Base]
        value = [build_untyped(Child, name="a", x=None, y=1), Child(name="b", x=1, y=2)]
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(cls, value)
        assert exc.value.messages == {0: {"x": [REQUIRED_ERROR]}}

    @pytest.mark.parametrize("value", [ChildWithValidator(name="a", x=0), GrandchildWithValidator(name="a", x=0)])
    def test_validator_in_lazy_annotation(self, value: Any) -> None:
        cls: Any = ChildWithValidator | Base
        with pytest.raises(marshmallow.ValidationError) as exc:
            mr.nuked.dump(cls, value)
        assert exc.value.messages == {"x": ["Invalid value."]}

    @pytest.mark.parametrize(
        ("cls", "value", "expected"),
        [
            pytest.param(OptionalChild | Base, None, None, id="optional_alias"),
            pytest.param(ChildOrInt | Base, 1, 1, id="alias"),
            pytest.param(Child | Base, Child(name="a", x=1, y=2), {"name": "a", "x": 1, "y": 2}, id="child_first"),
            pytest.param(Base | Child, Child(name="a", x=1, y=2), {"name": "a"}, id="base_first"),
            pytest.param(
                WithNoneIncluded | WithNoneIgnored,
                build_untyped(WithNoneIgnored, x=None),
                {},
                id="child_with_other_none_value_handling",
            ),
            pytest.param(GenericBase[int] | GenericBase[str], GenericBase(value="a"), {"value": "a"}, id="same_class"),
            pytest.param(
                GenericBase[Any] | GenericBase[datetime.date],
                GenericBase(value=datetime.date(2026, 12, 22)),
                {"value": "2026-12-22"},
                id="same_class_after_any",
            ),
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
