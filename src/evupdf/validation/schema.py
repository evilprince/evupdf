"""JSON Schema checks for planner output.

A caller may pass a JSON Schema object. A flat map of field names to
``string``, ``number``, ``integer``, ``boolean``, or ``date`` is converted
into an object schema. That convenience form cannot express nested objects,
arrays, or required fields.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError

from evupdf.exceptions import SchemaValidationError

_SCHEMA_MARKERS = frozenset(
    {
        "$schema",
        "$id",
        "$ref",
        "type",
        "properties",
        "required",
        "items",
        "prefixItems",
        "oneOf",
        "anyOf",
        "allOf",
        "additionalProperties",
    }
)
_CONVENIENCE: dict[str, dict[str, str]] = {
    "string": {"type": "string"},
    "number": {"type": "number"},
    "integer": {"type": "integer"},
    "boolean": {"type": "boolean"},
    "date": {"type": "string", "format": "date"},
}
_FORMATS = FormatChecker()


def normalize_schema(schema: Mapping[str, Any]) -> dict[str, Any]:
    """Return a JSON Schema object for ``schema``."""

    if not schema:
        raise SchemaValidationError("A schema is required", path="<schema>")
    body = dict(schema)
    if _SCHEMA_MARKERS.intersection(body):
        _check_schema(body)
        return body
    properties: dict[str, dict[str, str]] = {}
    for key, value in body.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise SchemaValidationError(
                "Pass a JSON Schema object for nested fields",
                path="<schema>",
            )
        translated = _CONVENIENCE.get(value)
        if translated is None:
            raise SchemaValidationError(
                f"{key}: unsupported field type {value!r}",
                path=key,
            )
        properties[key] = translated
    converted = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    _check_schema(converted)
    return converted


def validate_instance(instance: Any, schema: Mapping[str, Any]) -> None:
    """Raise :class:`SchemaValidationError` when ``instance`` misses ``schema``."""

    body = dict(schema)
    validator = _check_schema(body)
    errors = sorted(validator.iter_errors(instance), key=lambda item: list(item.absolute_path))
    if not errors:
        return
    first = errors[0]
    path = ".".join(str(part) for part in first.absolute_path) or "<root>"
    raise SchemaValidationError(f"{path}: {first.message}", path=path)


def _check_schema(schema: dict[str, Any]) -> Draft202012Validator:
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise SchemaValidationError(f"Invalid JSON Schema: {exc.message}", path="<schema>") from exc
    return Draft202012Validator(schema, format_checker=_FORMATS)
