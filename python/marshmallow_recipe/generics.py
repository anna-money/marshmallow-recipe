import contextlib
import dataclasses
import datetime
import decimal
import enum
import types
import typing
import uuid
from collections.abc import Mapping
from typing import Annotated, Any, Generic, Literal, Never, NewType, TypeAliasType, TypeVar, Union, get_args, get_origin

_GenericAlias: type[typing._GenericAlias] = typing._GenericAlias  # ty: ignore[missing-attribute]  # noqa: SLF001


# ty: ignore[invalid-type-form]
type TypeLike = type | TypeVar | types.UnionType | types.GenericAlias | _GenericAlias | NewType
type FieldsTypeMap = dict[str, TypeLike]
type TypeVarMap = dict[TypeVar, TypeLike]
type FieldsClassMap = dict[str, TypeLike]
type ClassTypeVarMap = dict[TypeLike, TypeVarMap]
type FieldsTypeVarMap = dict[str, TypeVarMap]


def unwrap_type_alias(cls: Any) -> Any:
    while isinstance(cls, TypeAliasType):
        cls = cls.__value__
    return cls


def is_union_type(t: Any) -> bool:
    return isinstance(t, types.UnionType) or get_origin(t) is Union


def get_union_members(t: Any) -> list[Any]:
    """Return the members of the union ``t`` with the unions behind type aliases flattened."""
    members = []
    for member in get_args(t):
        unwrapped = unwrap_type_alias(member)
        members.extend(get_union_members(unwrapped) if is_union_type(unwrapped) else [member])
    return members


_DICT_KEY_TYPES: frozenset[type] = frozenset(
    {bool, bytes, datetime.date, datetime.datetime, datetime.time, decimal.Decimal, float, int, str, uuid.UUID}
)


def validate_dict_key_type(t: Any) -> None:
    """Reject dict key types that cannot be represented as a JSON object key.

    JSON object keys are strings, so a key type is usable only when its field serialises
    to a JSON scalar. Containers, nested dataclasses, unions and ``Optional`` have no key
    form and are rejected while the schema is built rather than on first dump. A
    ``datetime`` key must use a format that produces a string, so ``format="timestamp"``
    is rejected too, and an enum or ``Literal`` key must hold strings. An ``Any`` key is
    accepted and passed through unchecked, as an unsubscripted ``dict`` is.
    """
    if t is Any:
        return
    unwrapped = t
    datetime_format = None
    while True:
        if isinstance(unwrapped, TypeAliasType):
            unwrapped = unwrapped.__value__
        elif isinstance(unwrapped, NewType):
            unwrapped = unwrapped.__supertype__
        elif get_origin(unwrapped) is Annotated:
            unwrapped, *annotations = get_args(unwrapped)
            for annotation in annotations:
                if isinstance(annotation, Mapping) and "format" in annotation:
                    datetime_format = annotation["format"]
        else:
            break
    if unwrapped is datetime.datetime and datetime_format == "timestamp":
        raise ValueError(
            f"Unsupported dict key {t=}: format='timestamp' does not produce a string, use an iso or strftime format"
        )
    if unwrapped in _DICT_KEY_TYPES:
        return
    if get_origin(unwrapped) is Literal and all(isinstance(value, str) for value in get_args(unwrapped)):
        return
    if isinstance(unwrapped, type) and issubclass(unwrapped, enum.Enum) and issubclass(unwrapped, str):
        return
    raise ValueError(f"Unsupported dict key {t=}")


def extract_type(data: Any, cls: type | None) -> type:
    if cls is not None:
        cls = unwrap_type_alias(cls)
        if is_union_type(cls):
            cls = None

    data_type = _get_orig_class(data) or type(data)

    if not _is_unsubscripted_type(data_type):
        if cls and data_type != cls:
            raise ValueError(f"{cls=} is invalid but can be removed, actual type is {data_type}")
        return data_type

    if not cls:
        raise ValueError(f"Explicit cls required for unsubscripted type {data_type}")

    if _is_unsubscripted_type(cls) or get_origin(cls) != data_type:
        raise ValueError(f"{cls=} is not subscripted version of {data_type}")

    return cls


def get_fields_type_map(cls: type) -> FieldsTypeMap:
    origin: type = get_origin(cls) or cls
    if not dataclasses.is_dataclass(origin):
        raise ValueError(f"{origin} is not a dataclass")

    class_type_var_map = get_class_type_var_map(cls)
    fields_class_map = get_fields_class_map(origin)
    field_type_hints = typing.get_type_hints(origin, include_extras=True)
    return {
        f.name: build_subscripted_type(field_type_hints[f.name], class_type_var_map.get(fields_class_map[f.name], {}))
        for f in dataclasses.fields(origin)
    }


def inherits_field(cls: type, base: type, name: str) -> bool:
    """Return whether ``cls`` takes the field ``name`` from ``base`` unchanged, whatever the arguments of ``cls`` are."""
    base_origin = get_origin(base) or base
    if base_origin not in cls.__mro__:
        return False

    owner = get_fields_class_map(cls)[name]
    if owner is not get_fields_class_map(base_origin)[name]:
        return False

    with contextlib.suppress(NameError):
        if typing.get_type_hints(cls)[name] != typing.get_type_hints(owner)[name]:
            return False

    field_type = typing.get_type_hints(owner, include_extras=True)[name]
    params: Any = (field_type,) if isinstance(field_type, TypeVar) else _get_params(field_type)
    if not params:
        return True

    any_cls: Any = cls
    if class_params := _get_params(cls):
        any_cls = any_cls[(Never,) * len(class_params)]
    type_var_map = get_class_type_var_map(any_cls).get(owner, {})
    base_type_var_map = get_class_type_var_map(base)[owner]
    return all(type_var_map.get(param) == base_type_var_map[param] for param in params)


def get_fields_class_map(cls: type) -> FieldsClassMap:
    if not dataclasses.is_dataclass(cls):
        raise ValueError(f"{cls} is not a dataclass")

    names: dict[str, dataclasses.Field] = {}
    result: FieldsClassMap = {}

    mro = cls.__mro__
    for cls in (*mro[-1:0:-1], cls):
        if not dataclasses.is_dataclass(cls):
            continue
        for field in dataclasses.fields(cls):
            if names.get(field.name) != field:
                names[field.name] = field
                result[field.name] = cls

    return result


def build_subscripted_type(t: TypeLike, type_var_map: TypeVarMap) -> TypeLike:
    if isinstance(t, TypeVar):
        return build_subscripted_type(type_var_map[t], type_var_map)

    origin = get_origin(t)
    if origin is Union or origin is types.UnionType:
        return Union[*(build_subscripted_type(x, type_var_map) for x in get_args(t))]  # ty: ignore[invalid-type-form]

    if origin is Annotated:
        t, *annotations = get_args(t)
        return Annotated[build_subscripted_type(t, type_var_map), *annotations]

    if origin and isinstance(t, types.GenericAlias):
        return types.GenericAlias(origin, tuple(build_subscripted_type(x, type_var_map) for x in get_args(t)))

    if origin and isinstance(t, _GenericAlias):
        return _GenericAlias(origin, tuple(build_subscripted_type(x, type_var_map) for x in get_args(t)))

    return subscript_with_any(t)


def get_class_type_var_map(t: TypeLike) -> ClassTypeVarMap:
    class_type_var_map: ClassTypeVarMap = {}
    _build_class_type_var_map(t, class_type_var_map)
    return class_type_var_map


def _build_class_type_var_map(t: TypeLike, class_type_var_map: ClassTypeVarMap) -> None:
    if _get_params(t):
        raise ValueError(f"Expected subscripted generic, but got unsubscripted {t}")

    type_var_map: TypeVarMap = {}
    origin = get_origin(t) or t
    params = _get_params(origin)
    args = get_args(t)
    if params or args:
        if not params or not args or len(params) != len(args):
            raise ValueError(f"Unexpected generic {t}")
        for i, parameter in enumerate(params):
            assert isinstance(parameter, TypeVar)
            type_var_map[parameter] = args[i]
        if origin not in class_type_var_map:
            class_type_var_map[origin] = type_var_map
        elif class_type_var_map[origin] != type_var_map:
            raise ValueError(
                f"Incompatible Base class {origin} with generic args {class_type_var_map[origin]} and {type_var_map}"
            )

    if orig_bases := _get_orig_bases(origin):
        for orig_base in orig_bases:
            if get_origin(orig_base) is Generic:
                continue
            subscripted_base = build_subscripted_type(orig_base, type_var_map)
            _build_class_type_var_map(subscripted_base, class_type_var_map)


def _is_unsubscripted_type(t: TypeLike) -> bool:
    return bool(_get_params(t)) or any(_is_unsubscripted_type(arg) for arg in get_args(t) or [])


def _get_orig_class(t: Any) -> type | None:
    return getattr(t, "__orig_class__", None)


def _get_params(t: Any) -> tuple[TypeLike, ...] | None:
    return getattr(t, "__parameters__", None)


def _get_orig_bases(t: Any) -> tuple[TypeLike, ...] | None:
    return getattr(t, "__orig_bases__", None)


def subscript_with_any(t: TypeLike) -> TypeLike:
    """Subscript an unsubscripted container with ``Any``, so bare ``dict`` reads as ``dict[Any, Any]``."""
    if t is list:
        return list[Any]
    if t is set:
        return set[Any]
    if t is frozenset:
        return frozenset[Any]
    if t is dict:
        return dict[Any, Any]
    if t is Mapping:
        return Mapping[Any, Any]
    if t is tuple:
        return tuple[Any, ...]
    return t
