from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from jsonschema.validators import validator_for
from referencing import Registry, Resource

from rflow_project import bind_schema
from execution_runtime import (
    DEFAULT_SCHEMA_STORE,
    ExecutionValidationError,
    RFLOW_FORMAT_CHECKER,
)


class SchemaRegistryError(RuntimeError):
    pass


def build_registry(schema_root: Path) -> Registry:
    registry = Registry()
    try:
        paths = sorted(schema_root.glob("*.schema.json"))
        if not paths:
            raise SchemaRegistryError(f"No schemas found under {schema_root}")
        for path in paths:
            document = bind_schema(json.loads(path.read_text(encoding="utf-8")))
            schema_id = document.get("$id")
            if not isinstance(schema_id, str) or not schema_id:
                raise SchemaRegistryError(f"Schema lacks $id: {path}")
            resource = Resource.from_contents(document)
            registry = registry.with_resource(schema_id, resource)
            registry = registry.with_resource(path.resolve().as_uri(), resource)
    except (OSError, json.JSONDecodeError) as exc:
        raise SchemaRegistryError(f"Cannot build offline schema registry: {exc}") from exc
    return registry


def build_validator(
    schema_path: Path,
    schema_root: Path | None = None,
    *,
    format_checker: Any | None = None,
) -> Any:
    try:
        document = bind_schema(json.loads(schema_path.read_text(encoding="utf-8")))
        root = schema_root or schema_path.parent
        registry = build_registry(root)
        validator_class = validator_for(document)
        validator_class.check_schema(document)
        return validator_class(
            document,
            registry=registry,
            format_checker=format_checker or RFLOW_FORMAT_CHECKER,
        )
    except (OSError, json.JSONDecodeError, ExecutionValidationError) as exc:
        raise SchemaRegistryError(f"Cannot compile schema {schema_path}: {exc}") from exc


def validate(document: dict[str, Any], schema_name: str) -> None:
    DEFAULT_SCHEMA_STORE.validate(document, schema_name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline current-schema validator")
    parser.add_argument("schema")
    parser.add_argument("document")
    args = parser.parse_args(argv)
    try:
        value = json.loads(Path(args.document).read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ExecutionValidationError("Document must be a JSON object")
        validate(value, args.schema)
    except (OSError, json.JSONDecodeError, ExecutionValidationError) as exc:
        print(f"ERROR: {exc}")
        return 2
    print(f"OK: {args.document} validates as {args.schema}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
