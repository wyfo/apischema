import sys
from datetime import date
from typing import Any, Dict, Mapping, TypedDict

import pytest
from typing_extensions import NotRequired, Required

from apischema import ValidationError, deserialize, serialize
from apischema.json_schema import deserialization_schema, serialization_schema
from apischema.metadata import alias, flatten
from apischema.typing import Annotated

if sys.version_info < (3, 9):
    from typing_extensions import TypedDict  # type: ignore # noqa


class MyDict(dict):
    pass


@pytest.mark.parametrize(
    "tp", [dict, Dict[int, Any], pytest.param(MyDict, marks=pytest.mark.xfail), Mapping]
)
def test_dict(tp):
    with pytest.raises(ValueError, match="string-convertible keys"):
        deserialization_schema(tp)
    with pytest.raises(ValueError, match="string-convertible keys"):
        serialization_schema(tp)


class TD1(TypedDict, total=False):
    key1: str


class TD2(TypedDict):
    key2: int


class TD3(TD1, TD2, total=False):
    key3: bool


def test_typed_dict():
    assert (
        deserialization_schema(TD3)
        == serialization_schema(TD3)
        == {
            "type": "object",
            "properties": {
                "key1": {"type": "string"},
                "key2": {"type": "integer"},
                "key3": {"type": "boolean"},
            },
            "required": ["key2"],
            "additionalProperties": False,
            "$schema": "http://json-schema.org/draft/2020-12/schema#",
        }
    )
    assert deserialize(TD3, {"Key2": 0, "Key3": True}, aliaser=str.capitalize) == {
        "key2": 0,
        "key3": True,
    }
    with pytest.raises(ValidationError):
        assert deserialize(TD3, {})
    assert serialize(TD1, {"key1": ""}) == {"key1": ""}


class Total(TypedDict):
    count: "NotRequired[int]"


class Partial(TypedDict, total=False):
    count: 'Required[Annotated[int, alias("n")]]'
    start: NotRequired[Annotated[date, alias("from")]]


def test_not_required():
    schema = deserialization_schema(Total)
    assert schema == serialization_schema(Total)
    assert schema["properties"]["count"] == {"type": "integer"}
    assert "required" not in schema
    assert deserialize(Total, {}) == {}
    with pytest.raises(ValidationError):
        deserialize(Total, {"count": None})


def test_required_with_annotations():
    schema = deserialization_schema(Partial)
    assert schema == serialization_schema(Partial)
    assert schema["required"] == ["n"]
    with pytest.raises(ValidationError):
        deserialize(Partial, {})
    data = {"n": 0, "from": "1970-01-01"}
    obj = deserialize(Partial, data)
    assert obj == {"count": 0, "start": date(1970, 1, 1)}
    assert serialize(Partial, obj) == data


class SimpleAdditional(TypedDict):
    key: str


class ComplexAdditional(TypedDict):
    key: date


class AggregateAdditional(TypedDict):
    simple: Annotated[SimpleAdditional, flatten]


@pytest.mark.parametrize(
    "cls", [SimpleAdditional, ComplexAdditional, AggregateAdditional]
)
def test_additional_properties(cls):
    data = {"key": "1970-01-01", "additional": 42}
    with pytest.raises(ValidationError):
        deserialize(cls, data)
    typed_dict = deserialize(cls, data, additional_properties=True)
    assert typed_dict["additional"] == 42
    assert "additional" not in serialize(cls, typed_dict)
    assert serialize(cls, typed_dict, additional_properties=True)["additional"] == 42
