import dataclasses
import datetime
import decimal
import enum
import types
import typing
import uuid
from collections.abc import Mapping
from typing import Annotated, Any, Generic, Literal, NewType, TypeAliasType, TypeVar, Union, get_args, get_origin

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


def get_dataclass_union_members(t: Any) -> list[Any]:
    """Return the members of the union ``t`` except ``None``, with type aliases unwrapped and nested unions flattened.

    Raise unless every member is a dataclass, subscripted if it is generic.
    """
    members = []
    for member in get_args(t):
        unwrapped = unwrap_type_alias(member)
        if is_union_type(unwrapped):
            members.extend(get_dataclass_union_members(unwrapped))
        elif unwrapped is not types.NoneType:
            if not dataclasses.is_dataclass(get_origin(unwrapped) or unwrapped):
                raise ValueError(f"{member} is not a dataclass")
            if _is_unsubscripted_type(unwrapped):
                raise ValueError(f"{member} is not subscripted")
            members.append(unwrapped)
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


def get_dataclass_type(data: Any) -> type:
    """Return ``type(data)``, raising unless it is a non-generic dataclass.

    A generic dataclass is always rejected: whether its instance remembers the type arguments
    depends on ``slots``, ``frozen`` and on how the instance was created.
    """
    cls = type(data)
    if not dataclasses.is_dataclass(cls):
        raise ValueError(f"{cls} is not a dataclass")
    if _is_unsubscripted_type(cls):
        raise ValueError(f"Explicit cls required for unsubscripted type {cls}")
    return cls


def get_dump_type(cls: type | None, data: Any) -> type:
    """Return the type to dump ``data`` as: ``cls`` if it is given, the type of ``data`` otherwise.

    ``data`` must be an instance of ``cls`` or of its subclass, which is dumped with the fields of ``cls`` only.
    """
    if cls is None:
        return get_dataclass_type(data)
    unwrapped = unwrap_type_alias(cls)
    if (get_origin(unwrapped) or unwrapped) not in type(data).__mro__:
        raise ValueError(f"{cls=} is invalid, actual type is {type(data)}")
    if _is_unsubscripted_type(unwrapped):
        raise ValueError(f"{cls=} is not subscripted version of {type(data)}")
    return unwrapped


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
