import dataclasses
from collections.abc import Callable
from typing import Any, assert_type

import pytest

import marshmallow_recipe as mr


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class User:
    id: int
    name: str


def _dump_any(data: Any) -> dict[str, Any]:
    return mr.dump(data)


def _dump_object(data: object) -> dict[str, Any]:
    return mr.dump(data)


def _dump_type_var[T](data: T) -> dict[str, Any]:
    return mr.dump(data)


def _dump_optional(data: User | None) -> dict[str, Any]:
    return mr.dump(data)


def _nuked_dump_any(data: Any) -> dict[str, Any]:
    return mr.nuked.dump(data)


def _nuked_dump_object(data: object) -> dict[str, Any]:
    return mr.nuked.dump(data)


def _nuked_dump_type_var[T](data: T) -> dict[str, Any]:
    return mr.nuked.dump(data)


def _nuked_dump_optional(data: User | None) -> dict[str, Any]:
    return mr.nuked.dump(data)


def _nuked_dump_wrapper[T](cls: type[T], data: T) -> list[dict[str, Any]]:
    return mr.nuked.dump(cls, data)


def _nuked_dump_dynamic_cls(cls: type[Any], data: Any) -> list[dict[str, Any]]:
    return mr.nuked.dump(cls, data)


def test_return_types() -> None:
    user = User(id=1, name="John")
    expected = {"id": 1, "name": "John"}
    assert assert_type(mr.dump(user), dict[str, Any]) == expected
    assert assert_type(mr.dump(User, user), dict[str, Any]) == expected
    assert assert_type(mr.nuked.dump(user), dict[str, Any]) == expected
    assert assert_type(mr.nuked.dump(User, user), Any) == expected
    assert assert_type(mr.nuked.dump(cls=User, data=user), Any) == expected
    assert assert_type(mr.nuked.dump(list[User], [user]), Any) == [expected]


@pytest.mark.parametrize(
    "dump",
    [
        _dump_any,
        _dump_object,
        _dump_type_var,
        _dump_optional,
        _nuked_dump_any,
        _nuked_dump_object,
        _nuked_dump_type_var,
        _nuked_dump_optional,
    ],
)
def test_dump_without_cls_accepts_any_static_type(dump: Callable[[Any], dict[str, Any]]) -> None:
    assert dump(User(id=1, name="John")) == {"id": 1, "name": "John"}


@pytest.mark.parametrize("dump", [_nuked_dump_wrapper, _nuked_dump_dynamic_cls])
def test_nuked_dump_with_cls_is_assignable_to_any_type(dump: Callable[[Any, Any], list[dict[str, Any]]]) -> None:
    assert dump(list[User], [User(id=1, name="John")]) == [{"id": 1, "name": "John"}]
