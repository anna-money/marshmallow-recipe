import dataclasses
import datetime
import decimal
import json
import uuid
from collections.abc import Callable, Mapping, Sequence
from typing import Annotated, Any

import marshmallow
import pytest

import marshmallow_recipe as mr

from .conftest import (
    Address,
    CollectionHolder,
    ListOf,
    ListWithOwnIter,
    OptionalListOf,
    Priority,
    Serializer,
    Status,
    WithAnnotatedListItemValidation,
    WithDefaults,
    WithListAnnotatedItemValidation,
    WithListInvalidError,
    WithListItemTwoValidators,
    WithListItemValidation,
    WithListMaxLength,
    WithListMaxLengthError,
    WithListMinLength,
    WithListMinLengthError,
    WithListMinMaxLength,
    WithListMissing,
    WithListNoneError,
    WithListPostLoad,
    WithListRequiredError,
    WithListStripWhitespace,
    WithOptionalListItemValidation,
)


class TestListDump:
    @pytest.mark.parametrize(
        ("schema_type", "obj", "expected"),
        [
            (ListOf[str], ListOf[str](items=["a", "b", "c"]), b'{"items":["a","b","c"]}'),
            (ListOf[int], ListOf[int](items=[1, 2, 3]), b'{"items":[1,2,3]}'),
            (ListOf[float], ListOf[float](items=[1.5, 2.5, 3.5]), b'{"items":[1.5,2.5,3.5]}'),
            (ListOf[bool], ListOf[bool](items=[True, False, True]), b'{"items":[true,false,true]}'),
            (
                ListOf[decimal.Decimal],
                ListOf[decimal.Decimal](items=[decimal.Decimal("1.23"), decimal.Decimal("4.56")]),
                b'{"items":["1.23","4.56"]}',
            ),
            (
                ListOf[uuid.UUID],
                ListOf[uuid.UUID](
                    items=[
                        uuid.UUID("12345678-1234-5678-1234-567812345678"),
                        uuid.UUID("87654321-4321-8765-4321-876543218765"),
                    ]
                ),
                b'{"items":["12345678-1234-5678-1234-567812345678","87654321-4321-8765-4321-876543218765"]}',
            ),
            (
                ListOf[datetime.datetime],
                ListOf[datetime.datetime](items=[datetime.datetime(2024, 1, 15, 10, 30, 0, tzinfo=datetime.UTC)]),
                b'{"items":["2024-01-15T10:30:00+00:00"]}',
            ),
            (
                ListOf[datetime.date],
                ListOf[datetime.date](items=[datetime.date(2024, 1, 15)]),
                b'{"items":["2024-01-15"]}',
            ),
            (ListOf[datetime.time], ListOf[datetime.time](items=[datetime.time(10, 30, 0)]), b'{"items":["10:30:00"]}'),
        ],
    )
    def test_value(self, impl: Serializer, schema_type: type, obj: object, expected: bytes) -> None:
        result = impl.dump(schema_type, obj)
        assert result == expected

    @pytest.mark.parametrize(
        ("schema_type", "obj", "expected"),
        [
            (ListOf[Status], ListOf[Status](items=[Status.ACTIVE, Status.PENDING]), b'{"items":["active","pending"]}'),
            (ListOf[Priority], ListOf[Priority](items=[Priority.LOW, Priority.HIGH]), b'{"items":[1,3]}'),
        ],
    )
    def test_enum(self, impl: Serializer, schema_type: type, obj: object, expected: bytes) -> None:
        result = impl.dump(schema_type, obj)
        assert result == expected

    def test_dataclass(self, impl: Serializer) -> None:
        addr = Address(street="Main St", city="NYC", zip_code="10001")
        obj = ListOf[Address](items=[addr])
        result = impl.dump(ListOf[Address], obj)
        assert json.loads(result) == {"items": [{"street": "Main St", "city": "NYC", "zip_code": "10001"}]}

    def test_nested_list(self, impl: Serializer) -> None:
        obj = ListOf[list[int]](items=[[1, 2], [3, 4]])
        result = impl.dump(ListOf[list[int]], obj)
        assert result == b'{"items":[[1,2],[3,4]]}'

    def test_nested_dict(self, impl: Serializer) -> None:
        obj = ListOf[dict[str, int]](items=[{"a": 1}, {"b": 2}])
        result = impl.dump(ListOf[dict[str, int]], obj)
        assert result == b'{"items":[{"a":1},{"b":2}]}'

    def test_sequence(self, impl: Serializer) -> None:
        obj = ListOf[Sequence[int]](items=[[1, 2], [3, 4]])
        result = impl.dump(ListOf[Sequence[int]], obj)
        assert result == b'{"items":[[1,2],[3,4]]}'

    def test_mapping(self, impl: Serializer) -> None:
        obj = ListOf[Mapping[str, int]](items=[{"a": 1}, {"b": 2}])
        result = impl.dump(ListOf[Mapping[str, int]], obj)
        assert result == b'{"items":[{"a":1},{"b":2}]}'

    def test_optional_element(self, impl: Serializer) -> None:
        obj = ListOf[int | None](items=[1, None, 3])
        result = impl.dump(ListOf[int | None], obj)
        assert result == b'{"items":[1,null,3]}'

    def test_any(self, impl: Serializer) -> None:
        obj = ListOf[Any](items=[1, "two", 3.0, True, None])
        result = impl.dump(ListOf[Any], obj)
        assert result == b'{"items":[1,"two",3.0,true,null]}'

    def test_empty(self, impl: Serializer) -> None:
        obj = ListOf[int](items=[])
        result = impl.dump(ListOf[int], obj)
        assert result == b'{"items":[]}'

    @pytest.mark.parametrize(
        ("obj", "expected"),
        [(OptionalListOf[int](items=None), b"{}"), (OptionalListOf[int](items=[1, 2, 3]), b'{"items":[1,2,3]}')],
    )
    def test_optional(self, impl: Serializer, obj: OptionalListOf[int], expected: bytes) -> None:
        result = impl.dump(OptionalListOf[int], obj)
        assert result == expected

    @pytest.mark.parametrize(
        ("obj", "none_value_handling", "expected"),
        [
            (OptionalListOf[int](items=None), mr.NoneValueHandling.IGNORE, b"{}"),
            (OptionalListOf[int](items=None), mr.NoneValueHandling.INCLUDE, b'{"items":null}'),
            (OptionalListOf[int](items=[1, 2, 3]), mr.NoneValueHandling.INCLUDE, b'{"items":[1,2,3]}'),
        ],
    )
    def test_none_handling(
        self, impl: Serializer, obj: OptionalListOf[int], none_value_handling: mr.NoneValueHandling, expected: bytes
    ) -> None:
        result = impl.dump(OptionalListOf[int], obj, none_value_handling=none_value_handling)
        assert result == expected

    def test_item_validation(self, impl: Serializer) -> None:
        obj = WithListItemValidation(items=[5, 10, 15])
        result = impl.dump(WithListItemValidation, obj)
        assert result == b'{"items":[5,10,15]}'

    def test_annotated_item_validation_fail(self, impl: Serializer) -> None:
        obj = WithListAnnotatedItemValidation(items=[1, 0, 3])
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(WithListAnnotatedItemValidation, obj)
        assert exc.value.messages == {"items": {1: ["Invalid value."]}}

    @pytest.mark.parametrize(
        ("obj", "expected"), [(WithListMissing(), b"{}"), (WithListMissing(items=[1, 2, 3]), b'{"items":[1,2,3]}')]
    )
    def test_missing(self, impl: Serializer, obj: WithListMissing, expected: bytes) -> None:
        result = impl.dump(WithListMissing, obj)
        assert result == expected

    def test_unsubscripted(self, impl: Serializer) -> None:
        obj = CollectionHolder[list](items=["str", 123, {"a": "s"}])
        result = impl.dump(CollectionHolder[list], obj)
        assert result == b'{"items":["str",123,{"a":"s"}]}'

    @pytest.mark.parametrize(
        "obj",
        [
            pytest.param(ListOf[int](**{"items": "not a list"}), id="string"),  # ty: ignore[invalid-argument-type]
            pytest.param(ListOf[int](**{"items": {"a": 1}}), id="dict"),  # ty: ignore[invalid-argument-type]
            pytest.param(ListOf[int](**{"items": 123}), id="int"),  # ty: ignore[invalid-argument-type]
            pytest.param(ListOf[int](**{"items": (1, 2, 3)}), id="tuple"),  # ty: ignore[invalid-argument-type]
        ],
    )
    def test_invalid_type(self, impl: Serializer, obj: ListOf[int]) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(ListOf[int], obj)
        if impl.supports_proper_validation_errors_on_dump:
            assert exc.value.messages == {"items": ["Not a valid list."]}

    def test_custom_invalid_error(self, impl: Serializer) -> None:
        obj = WithListInvalidError(**{"items": "not a list"})  # ty: ignore[invalid-argument-type]
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(WithListInvalidError, obj)
        if impl.supports_proper_validation_errors_on_dump:
            assert exc.value.messages == {"items": ["Custom invalid message"]}

    @pytest.mark.parametrize(
        ("schema_type", "obj"),
        [
            pytest.param(WithListMinLength, WithListMinLength(items=[1, 2, 3]), id="min_length_ok"),
            pytest.param(WithListMaxLength, WithListMaxLength(items=[1, 2]), id="max_length_ok"),
            pytest.param(WithListMinMaxLength, WithListMinMaxLength(items=[1, 2, 3]), id="min_max_length_ok"),
        ],
    )
    def test_length_pass(self, impl: Serializer, schema_type: type, obj: object) -> None:
        impl.dump(schema_type, obj)

    @pytest.mark.parametrize(
        ("schema_type", "obj", "error_messages"),
        [
            pytest.param(
                WithListMinLength,
                WithListMinLength(items=[1]),
                {"items": ["Shorter than minimum length 2."]},
                id="min_length",
            ),
            pytest.param(
                WithListMaxLength,
                WithListMaxLength(items=[1, 2, 3, 4]),
                {"items": ["Longer than maximum length 3."]},
                id="max_length",
            ),
            pytest.param(
                WithListMinMaxLength,
                WithListMinMaxLength(items=[]),
                {"items": ["Shorter than minimum length 1."]},
                id="min_max_below",
            ),
            pytest.param(
                WithListMinMaxLength,
                WithListMinMaxLength(items=[1, 2, 3, 4, 5, 6]),
                {"items": ["Longer than maximum length 5."]},
                id="min_max_above",
            ),
            pytest.param(
                WithListMinLengthError,
                WithListMinLengthError(items=[1]),
                {"items": ["At least 2 items"]},
                id="min_length_custom_error",
            ),
            pytest.param(
                WithListMaxLengthError,
                WithListMaxLengthError(items=[1, 2, 3, 4]),
                {"items": ["At most 3 items"]},
                id="max_length_custom_error",
            ),
        ],
    )
    def test_length_fail(
        self, impl: Serializer, schema_type: type, obj: object, error_messages: dict[str, list[str]]
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(schema_type, obj)
        if impl.supports_proper_validation_errors_on_dump:
            assert exc.value.messages == error_messages

    @pytest.mark.parametrize(
        ("items", "error_messages"),
        [
            pytest.param(
                ["x", 1, "y"],
                {"items": {0: ["Not a valid integer."], 2: ["Not a valid integer."]}},
                id="around_valid_item",
            ),
            pytest.param(
                ListWithOwnIter([0], yielded=[1, "x"]),  # ty: ignore[invalid-argument-type]
                {"items": {1: ["Not a valid integer."]}},
                id="beyond_len",
            ),
        ],
    )
    def test_invalid_items(
        self, impl: Serializer, items: list[int], error_messages: dict[str, dict[int, list[str]]]
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(ListOf[int], ListOf[int](items=items))
        if impl.supports_proper_validation_errors_on_dump:
            assert exc.value.messages == error_messages

    @pytest.mark.parametrize(
        ("items", "expected"),
        [
            pytest.param(ListWithOwnIter([], yielded=[1, 2, 3]), b'{"items":[1,2,3]}', id="more_than_empty"),
            pytest.param(ListWithOwnIter([0], yielded=[1, 2, 3]), b'{"items":[1,2,3]}', id="more"),
            pytest.param(ListWithOwnIter([0, 0, 0, 0, 0], yielded=[1, 2, 3]), b'{"items":[1,2,3]}', id="fewer"),
            pytest.param(ListWithOwnIter([0, 0], yielded=[]), b'{"items":[]}', id="nothing"),
        ],
    )
    def test_own_iter(self, impl: Serializer, items: list[int], expected: bytes) -> None:
        result = impl.dump(ListOf[int], ListOf[int](items=items))
        assert result == expected

    @pytest.mark.parametrize(
        ("change", "expected"),
        [
            pytest.param(lambda items: items.append(4), {"items": [1, 2, 3, 4]}, id="append"),
            pytest.param(lambda items: items.clear(), {"items": [1]}, id="clear"),
        ],
    )
    def test_changed_by_item_validator(self, change: Callable[[list[int]], None], expected: dict[str, Any]) -> None:
        items = [1, 2, 3]

        def validate(value: int) -> bool:
            if value == 1:
                change(items)
            return True

        @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
        class DC:
            items: list[int] = dataclasses.field(metadata=mr.list_meta(validate_item=validate))

        result = mr.nuked.dump(DC, DC(items=items))
        assert result == expected


class TestListLoad:
    def test_item_validation_skips_null(self, impl: Serializer) -> None:
        result = impl.load(WithOptionalListItemValidation, b'{"items":[null,1]}')
        assert result == WithOptionalListItemValidation(items=[None, 1])

    @pytest.mark.parametrize(
        ("schema_type", "data", "expected"),
        [
            (ListOf[str], b'{"items":["a","b","c"]}', ListOf[str](items=["a", "b", "c"])),
            (ListOf[int], b'{"items":[1,2,3]}', ListOf[int](items=[1, 2, 3])),
            (ListOf[float], b'{"items":[1.5,2.5,3.5]}', ListOf[float](items=[1.5, 2.5, 3.5])),
            (ListOf[bool], b'{"items":[true,false,true]}', ListOf[bool](items=[True, False, True])),
            (
                ListOf[decimal.Decimal],
                b'{"items":["1.23","4.56"]}',
                ListOf[decimal.Decimal](items=[decimal.Decimal("1.23"), decimal.Decimal("4.56")]),
            ),
            (
                ListOf[uuid.UUID],
                b'{"items":["12345678-1234-5678-1234-567812345678","87654321-4321-8765-4321-876543218765"]}',
                ListOf[uuid.UUID](
                    items=[
                        uuid.UUID("12345678-1234-5678-1234-567812345678"),
                        uuid.UUID("87654321-4321-8765-4321-876543218765"),
                    ]
                ),
            ),
            (
                ListOf[datetime.datetime],
                b'{"items":["2024-01-15T10:30:00+00:00"]}',
                ListOf[datetime.datetime](items=[datetime.datetime(2024, 1, 15, 10, 30, 0, tzinfo=datetime.UTC)]),
            ),
            (
                ListOf[datetime.date],
                b'{"items":["2024-01-15"]}',
                ListOf[datetime.date](items=[datetime.date(2024, 1, 15)]),
            ),
            (ListOf[datetime.time], b'{"items":["10:30:00"]}', ListOf[datetime.time](items=[datetime.time(10, 30, 0)])),
        ],
    )
    def test_value(self, impl: Serializer, schema_type: type, data: bytes, expected: object) -> None:
        result = impl.load(schema_type, data)
        assert result == expected

    @pytest.mark.parametrize(
        ("schema_type", "data", "expected"),
        [
            (ListOf[Status], b'{"items":["active","pending"]}', ListOf[Status](items=[Status.ACTIVE, Status.PENDING])),
            (ListOf[Priority], b'{"items":[1,3]}', ListOf[Priority](items=[Priority.LOW, Priority.HIGH])),
        ],
    )
    def test_enum(self, impl: Serializer, schema_type: type, data: bytes, expected: object) -> None:
        result = impl.load(schema_type, data)
        assert result == expected

    def test_dataclass(self, impl: Serializer) -> None:
        addr = Address(street="Main St", city="NYC", zip_code="10001")
        data = b'{"items":[{"street":"Main St","city":"NYC","zip_code":"10001"}]}'
        result = impl.load(ListOf[Address], data)
        assert result == ListOf[Address](items=[addr])

    def test_nested_list(self, impl: Serializer) -> None:
        data = b'{"items":[[1,2],[3,4]]}'
        result = impl.load(ListOf[list[int]], data)
        assert result == ListOf[list[int]](items=[[1, 2], [3, 4]])

    def test_nested_dict(self, impl: Serializer) -> None:
        data = b'{"items":[{"a":1},{"b":2}]}'
        result = impl.load(ListOf[dict[str, int]], data)
        assert result == ListOf[dict[str, int]](items=[{"a": 1}, {"b": 2}])

    def test_sequence(self, impl: Serializer) -> None:
        data = b'{"items":[[1,2],[3,4]]}'
        result = impl.load(ListOf[Sequence[int]], data)
        assert result == ListOf[Sequence[int]](items=[[1, 2], [3, 4]])

    def test_mapping(self, impl: Serializer) -> None:
        data = b'{"items":[{"a":1},{"b":2}]}'
        result = impl.load(ListOf[Mapping[str, int]], data)
        assert result == ListOf[Mapping[str, int]](items=[{"a": 1}, {"b": 2}])

    def test_optional_element(self, impl: Serializer) -> None:
        data = b'{"items":[1,null,3]}'
        result = impl.load(ListOf[int | None], data)
        assert result == ListOf[int | None](items=[1, None, 3])

    def test_any(self, impl: Serializer) -> None:
        data = b'{"items":[1,"two",3.0,true,null]}'
        result = impl.load(ListOf[Any], data)
        assert result == ListOf[Any](items=[1, "two", 3.0, True, None])

    def test_empty(self, impl: Serializer) -> None:
        data = b'{"items":[]}'
        result = impl.load(ListOf[int], data)
        assert result == ListOf[int](items=[])

    @pytest.mark.parametrize(
        ("data", "expected"),
        [(b"{}", OptionalListOf[int](items=None)), (b'{"items":[1,2,3]}', OptionalListOf[int](items=[1, 2, 3]))],
    )
    def test_optional(self, impl: Serializer, data: bytes, expected: OptionalListOf[int]) -> None:
        result = impl.load(OptionalListOf[int], data)
        assert result == expected

    @pytest.mark.parametrize(
        "cls",
        [
            pytest.param(WithListItemValidation, id="field"),
            pytest.param(WithAnnotatedListItemValidation, id="annotated"),
            pytest.param(WithListAnnotatedItemValidation, id="annotated_item"),
        ],
    )
    def test_item_validation_pass(self, impl: Serializer, cls: type) -> None:
        data = b'{"items":[1,2,3]}'
        result = impl.load(cls, data)
        assert result == cls(items=[1, 2, 3])

    def test_item_annotated_custom_invalid_error(self, impl: Serializer) -> None:
        @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
        class DC:
            items: list[Annotated[int, mr.meta(invalid_error="Custom invalid message")]]

        data = b'{"items":[1,"zz",3]}'
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(DC, data)
        assert exc.value.messages == {"items": {1: ["Custom invalid message"]}}

    @pytest.mark.parametrize(
        "cls",
        [
            pytest.param(WithListItemValidation, id="field"),
            pytest.param(WithAnnotatedListItemValidation, id="annotated"),
            pytest.param(WithListAnnotatedItemValidation, id="annotated_item"),
        ],
    )
    @pytest.mark.parametrize(
        ("data", "error_messages"),
        [
            pytest.param(b'{"items":[1,0,3]}', {"items": {1: ["Invalid value."]}}, id="zero"),
            pytest.param(b'{"items":[1,-5,3]}', {"items": {1: ["Invalid value."]}}, id="negative"),
        ],
    )
    def test_item_validation_fail(
        self, impl: Serializer, cls: type, data: bytes, error_messages: dict[str, dict[int, list[str]]]
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(cls, data)
        assert exc.value.messages == error_messages

    def test_item_two_validators_pass(self, impl: Serializer) -> None:
        data = b'{"items":[1,50,99]}'
        result = impl.load(WithListItemTwoValidators, data)
        assert result == WithListItemTwoValidators(items=[1, 50, 99])

    @pytest.mark.parametrize(
        ("data", "error_messages"),
        [
            pytest.param(b'{"items":[1,0,50]}', {"items": {1: ["Invalid value."]}}, id="first_fails"),
            pytest.param(b'{"items":[1,150,50]}', {"items": {1: ["Invalid value."]}}, id="second_fails"),
        ],
    )
    def test_item_two_validators_fail(
        self, impl: Serializer, data: bytes, error_messages: dict[str, dict[int, list[str]]]
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(WithListItemTwoValidators, data)
        assert exc.value.messages == error_messages

    def test_item_wrong_type(self, impl: Serializer) -> None:
        data = b'{"items":[1,"not_int",3]}'
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(ListOf[int], data)
        assert exc.value.messages == {"items": {1: ["Not a valid integer."]}}

    @pytest.mark.parametrize(
        ("data", "error_messages"),
        [
            pytest.param(b'{"items":"not_a_list"}', {"items": ["Not a valid list."]}, id="string"),
            pytest.param(b'{"items":{"key":1}}', {"items": ["Not a valid list."]}, id="object"),
        ],
    )
    def test_wrong_type(self, impl: Serializer, data: bytes, error_messages: dict[str, list[str]]) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(ListOf[int], data)
        assert exc.value.messages == error_messages

    def test_missing_required(self, impl: Serializer) -> None:
        data = b"{}"
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(ListOf[int], data)
        assert exc.value.messages == {"items": ["Missing data for required field."]}

    @pytest.mark.parametrize(
        ("data", "schema_type", "error_messages"),
        [
            pytest.param(b"{}", WithListRequiredError, {"items": ["Custom required message"]}, id="required"),
            pytest.param(b'{"items":null}', WithListNoneError, {"items": ["Custom none message"]}, id="none"),
            pytest.param(
                b'{"items":"not_a_list"}', WithListInvalidError, {"items": ["Custom invalid message"]}, id="invalid"
            ),
        ],
    )
    def test_custom_error(
        self, impl: Serializer, data: bytes, schema_type: type, error_messages: dict[str, list[str]]
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(schema_type, data)
        assert exc.value.messages == error_messages

    @pytest.mark.parametrize(
        ("data", "expected"), [(b"{}", WithListMissing()), (b'{"items":[1,2,3]}', WithListMissing(items=[1, 2, 3]))]
    )
    def test_missing(self, impl: Serializer, data: bytes, expected: WithListMissing) -> None:
        result = impl.load(WithListMissing, data)
        assert result == expected

    def test_strip_whitespace(self, impl: Serializer) -> None:
        data = b'{"items":[" hello "," world "]}'
        result = impl.load(WithListStripWhitespace, data)
        assert result == WithListStripWhitespace(items=["hello", "world"])

    def test_post_load_per_item(self, impl: Serializer) -> None:
        data = b'{"items":["hello","world"]}'
        result = impl.load(WithListPostLoad, data)
        assert result == WithListPostLoad(items=["HELLO", "WORLD"])

    @pytest.mark.parametrize(
        ("schema_type", "data", "expected"),
        [
            pytest.param(
                WithListMinLength, b'{"items":[1,2,3]}', WithListMinLength(items=[1, 2, 3]), id="min_length_ok"
            ),
            pytest.param(WithListMaxLength, b'{"items":[1,2]}', WithListMaxLength(items=[1, 2]), id="max_length_ok"),
            pytest.param(
                WithListMinMaxLength,
                b'{"items":[1,2,3]}',
                WithListMinMaxLength(items=[1, 2, 3]),
                id="min_max_length_ok",
            ),
        ],
    )
    def test_length_pass(self, impl: Serializer, schema_type: type, data: bytes, expected: object) -> None:
        result = impl.load(schema_type, data)
        assert result == expected

    @pytest.mark.parametrize(
        ("schema_type", "data", "error_messages"),
        [
            pytest.param(
                WithListMinLength, b'{"items":[1]}', {"items": ["Shorter than minimum length 2."]}, id="min_length"
            ),
            pytest.param(
                WithListMaxLength, b'{"items":[1,2,3,4]}', {"items": ["Longer than maximum length 3."]}, id="max_length"
            ),
            pytest.param(
                WithListMinMaxLength, b'{"items":[]}', {"items": ["Shorter than minimum length 1."]}, id="min_max_below"
            ),
            pytest.param(
                WithListMinMaxLength,
                b'{"items":[1,2,3,4,5,6]}',
                {"items": ["Longer than maximum length 5."]},
                id="min_max_above",
            ),
            pytest.param(
                WithListMinLengthError, b'{"items":[1]}', {"items": ["At least 2 items"]}, id="min_length_custom_error"
            ),
            pytest.param(
                WithListMaxLengthError,
                b'{"items":[1,2,3,4]}',
                {"items": ["At most 3 items"]},
                id="max_length_custom_error",
            ),
        ],
    )
    def test_length_fail(
        self, impl: Serializer, data: bytes, schema_type: type, error_messages: dict[str, list[str]]
    ) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(schema_type, data)
        assert exc.value.messages == error_messages

    def test_null_item_rejected(self, impl: Serializer) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(ListOf[int], b'{"items":[null]}')
        assert exc.value.messages == {"items": {0: ["Field may not be null."]}}

    def test_null_with_default(self, impl: Serializer) -> None:
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(WithDefaults, b'{"name":"n","items":null}')
        assert exc.value.messages == {"items": ["Field may not be null."]}


class TestRootListDump:
    @pytest.mark.parametrize(
        ("schema_type", "obj", "expected"),
        [
            (list[str], ["a", "b"], b'["a","b"]'),
            (list[int], [1, 2, 3], b"[1,2,3]"),
            (list[float], [1.5, 2.5], b"[1.5,2.5]"),
            (list[bool], [True, False], b"[true,false]"),
            (list[decimal.Decimal], [decimal.Decimal("1.23")], b'["1.23"]'),
            (
                list[uuid.UUID],
                [uuid.UUID("12345678-1234-5678-1234-567812345678")],
                b'["12345678-1234-5678-1234-567812345678"]',
            ),
            (
                list[datetime.datetime],
                [datetime.datetime(2024, 1, 15, 10, 30, 0, tzinfo=datetime.UTC)],
                b'["2024-01-15T10:30:00+00:00"]',
            ),
            (list[datetime.date], [datetime.date(2024, 1, 15)], b'["2024-01-15"]'),
            (list[datetime.time], [datetime.time(10, 30, 0)], b'["10:30:00"]'),
            (list[Status], [Status.ACTIVE, Status.PENDING], b'["active","pending"]'),
            (list[Priority], [Priority.LOW, Priority.HIGH], b"[1,3]"),
            (
                list[Address],
                [Address(street="Main St", city="NYC", zip_code="10001")],
                b'[{"street":"Main St","city":"NYC","zip_code":"10001"}]',
            ),
            (list[list[int]], [[1, 2], [3, 4]], b"[[1,2],[3,4]]"),
            (list[dict[str, int]], [{"a": 1}, {"b": 2}], b'[{"a":1},{"b":2}]'),
            (list[int | None], [1, None, 2], b"[1,null,2]"),
            (list[Any], [1, "two", None], b'[1,"two",null]'),
            (list, [1, "two", None], b'[1,"two",null]'),
            (list[int], [], b"[]"),
        ],
    )
    def test_value(self, impl: Serializer, schema_type: type, obj: object, expected: bytes) -> None:
        if not impl.supports_root_non_dataclasses:
            with pytest.raises(ValueError):
                impl.dump(schema_type, obj)
            return
        result = impl.dump(schema_type, obj)
        assert result == expected

    def test_invalid_items(self, impl: Serializer) -> None:
        items = ["x", 1, "y"]
        if not impl.supports_root_non_dataclasses:
            with pytest.raises(ValueError):
                impl.dump(list[int], items)
            return
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.dump(list[int], items)
        assert exc.value.messages == {0: ["Not a valid integer."], 2: ["Not a valid integer."]}

    def test_changed_by_item_validator(self) -> None:
        objs = []

        def validate(_: int) -> bool:
            objs.clear()
            return True

        @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
        class DC:
            value: int = dataclasses.field(metadata=mr.meta(validate=validate))

        objs.extend([DC(value=1), DC(value=2)])
        result = mr.nuked.dump(list[DC], objs)
        assert result == [{"value": 1}]


class TestRootListLoad:
    @pytest.mark.parametrize(
        ("schema_type", "data", "expected"),
        [
            (list[str], b'["a","b"]', ["a", "b"]),
            (list[int], b"[1,2,3]", [1, 2, 3]),
            (list[float], b"[1.5,2.5]", [1.5, 2.5]),
            (list[bool], b"[true,false]", [True, False]),
            (list[decimal.Decimal], b'["1.23"]', [decimal.Decimal("1.23")]),
            (
                list[uuid.UUID],
                b'["12345678-1234-5678-1234-567812345678"]',
                [uuid.UUID("12345678-1234-5678-1234-567812345678")],
            ),
            (
                list[datetime.datetime],
                b'["2024-01-15T10:30:00+00:00"]',
                [datetime.datetime(2024, 1, 15, 10, 30, 0, tzinfo=datetime.UTC)],
            ),
            (list[datetime.date], b'["2024-01-15"]', [datetime.date(2024, 1, 15)]),
            (list[datetime.time], b'["10:30:00"]', [datetime.time(10, 30, 0)]),
            (list[Status], b'["active","pending"]', [Status.ACTIVE, Status.PENDING]),
            (list[Priority], b"[1,3]", [Priority.LOW, Priority.HIGH]),
            (
                list[Address],
                b'[{"street":"Main St","city":"NYC","zip_code":"10001"}]',
                [Address(street="Main St", city="NYC", zip_code="10001")],
            ),
            (list[list[int]], b"[[1,2],[3,4]]", [[1, 2], [3, 4]]),
            (list[dict[str, int]], b'[{"a":1},{"b":2}]', [{"a": 1}, {"b": 2}]),
            (list[int | None], b"[1,null,2]", [1, None, 2]),
            (list[Any], b'[1,"two",null]', [1, "two", None]),
            (list, b'[1,"two",null]', [1, "two", None]),
            (list[int], b"[]", []),
        ],
    )
    def test_value(self, impl: Serializer, schema_type: type, data: bytes, expected: object) -> None:
        if not impl.supports_root_non_dataclasses:
            with pytest.raises(ValueError):
                impl.load(schema_type, data)
            return
        result = impl.load(schema_type, data)
        assert result == expected

    @pytest.mark.parametrize(
        ("schema_type", "data", "error_messages"),
        [
            pytest.param(list[int], b"[null]", {0: ["Field may not be null."]}, id="null_item"),
            pytest.param(list[list[int]], b"[[null]]", {0: {0: ["Field may not be null."]}}, id="null_nested_item"),
            pytest.param(
                list[int],
                b"[null,1,null]",
                {0: ["Field may not be null."], 2: ["Field may not be null."]},
                id="null_around_valid_item",
            ),
        ],
    )
    def test_null_item_rejected(
        self, impl: Serializer, schema_type: type, data: bytes, error_messages: dict[int, Any]
    ) -> None:
        if not impl.supports_root_non_dataclasses:
            with pytest.raises(ValueError):
                impl.load(schema_type, data)
            return
        with pytest.raises(marshmallow.ValidationError) as exc:
            impl.load(schema_type, data)
        assert exc.value.messages == error_messages

    def test_changed_by_item_validator(self) -> None:
        data = [{"value": 1}, {"value": 2}]

        def validate(_: int) -> bool:
            data.clear()
            return True

        @dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
        class DC:
            value: int = dataclasses.field(metadata=mr.meta(validate=validate))

        result = mr.nuked.load(list[DC], data)
        assert result == [DC(value=1)]


class TestListMetaValidation:
    @pytest.mark.parametrize("bound_name", ["min_length", "max_length"])
    def test_bool_bound_raises(self, bound_name: str) -> None:
        with pytest.raises(TypeError, match=f"{bound_name} must be int, got bool"):
            mr.list_meta(**{bound_name: True})  # ty: ignore[invalid-argument-type]

    @pytest.mark.parametrize("bound_name", ["min_length", "max_length"])
    def test_float_bound_raises(self, bound_name: str) -> None:
        with pytest.raises(TypeError, match=f"{bound_name} must be int, got float"):
            mr.list_meta(**{bound_name: 1.5})  # ty: ignore[invalid-argument-type]

    @pytest.mark.parametrize("bound_name", ["min_length", "max_length"])
    def test_str_bound_raises(self, bound_name: str) -> None:
        with pytest.raises(TypeError, match=f"{bound_name} must be int, got str"):
            mr.list_meta(**{bound_name: "1"})  # ty: ignore[invalid-argument-type]

    @pytest.mark.parametrize("bound_name", ["min_length", "max_length"])
    def test_negative_bound_raises(self, bound_name: str) -> None:
        with pytest.raises(ValueError, match=f"{bound_name} must be a non-negative integer, got -1"):
            mr.list_meta(**{bound_name: -1})  # ty: ignore[invalid-argument-type]

    def test_min_greater_than_max_raises(self) -> None:
        with pytest.raises(ValueError, match="min_length 5 must be less than or equal to max_length 3"):
            mr.list_meta(min_length=5, max_length=3)

    @pytest.mark.parametrize(
        "kwargs",
        [
            pytest.param({"min_length": 0}, id="min_zero"),
            pytest.param({"max_length": 0}, id="max_zero"),
            pytest.param({"min_length": 1, "max_length": 5}, id="min_max"),
            pytest.param({"min_length": 3, "max_length": 3}, id="min_eq_max"),
        ],
    )
    def test_valid_bounds(self, kwargs: dict[str, int]) -> None:
        mr.list_meta(**kwargs)  # ty: ignore[invalid-argument-type]
