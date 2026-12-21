"""Schema validation, canonical JSON and content digests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

from jsonschema import FormatChecker
from jsonschema.validators import validator_for
from referencing import Registry, Resource

from pflow_project import bind_schema
from pflow_timestamp import TimestampError, parse_timestamp


SCHEMA_ROOT = Path(__file__).resolve().parents[2] / "schemas"
EXECUTION_SCHEMAS = {
    "candidate_identity",
    "check_evidence",
    "execution_run",
    "worker_assignment",
    "worker_result",
    "judge_assignment",
    "judge_verdict",
    "judge_result",
    "batch_run",
    "pbench_dispatch_evidence",
}


PFLOW_FORMAT_CHECKER = FormatChecker()


@PFLOW_FORMAT_CHECKER.checks("date-time", raises=(TimestampError, TypeError))
def _is_pflow_timestamp(value: Any) -> bool:
    if value is None:
        return True
    if not isinstance(value, str):
        return False
    parse_timestamp(value)
    return True


class ExecutionValidationError(RuntimeError):
    pass


def canonical_json_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        + "\n"
    ).encode("utf-8")


def document_digest(value: Any, *, omit: Iterable[str] = ()) -> str:
    if isinstance(value, dict) and omit:
        value = {key: item for key, item in value.items() if key not in set(omit)}
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return read_json_snapshot(path)[0]


def read_json_snapshot(path: Path) -> tuple[dict[str, Any], bytes]:
    """Keep the exact bytes used to parse a digest-bound document."""
    try:
        data = path.read_bytes()
        value = json.loads(data.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ExecutionValidationError(f"Cannot read JSON {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ExecutionValidationError(f"JSON document must be an object: {path}")
    return value, data


class SchemaStore:
    """Caches schema documents and compiled validators until source mtimes change."""

    def __init__(self, schema_root: Path = SCHEMA_ROOT) -> None:
        self.schema_root = schema_root.resolve()
        self._fingerprint: tuple[tuple[str, int, int], ...] = ()
        self._validators: dict[str, Any] = {}
        self.load_count = 0

    def _source_fingerprint(self) -> tuple[tuple[str, int, int], ...]:
        return tuple(
            (path.name, path.stat().st_mtime_ns, path.stat().st_size)
            for path in sorted(self.schema_root.glob("*.schema.json"))
        )

    def _rebuild(self) -> None:
        documents: dict[str, dict[str, Any]] = {}
        registry = Registry()
        for path in sorted(self.schema_root.glob("*.schema.json")):
            document = bind_schema(read_json(path))
            schema_id = document.get("$id")
            if not isinstance(schema_id, str) or not schema_id:
                raise ExecutionValidationError(f"Schema lacks $id: {path}")
            documents[path.stem.removesuffix(".schema")] = document
            resource = Resource.from_contents(document)
            registry = registry.with_resource(schema_id, resource)
            registry = registry.with_resource(path.resolve().as_uri(), resource)
        validators: dict[str, Any] = {}
        for name, document in documents.items():
            validator_class = validator_for(document)
            validator_class.check_schema(document)
            validators[name] = validator_class(
                document,
                registry=registry,
                format_checker=PFLOW_FORMAT_CHECKER,
            )
        self._validators = validators
        self._fingerprint = self._source_fingerprint()
        self.load_count += 1

    def validator(self, schema_name: str) -> Any:
        current = self._source_fingerprint()
        if not self._validators or current != self._fingerprint:
            self._rebuild()
        try:
            return self._validators[schema_name]
        except KeyError as exc:
            raise ExecutionValidationError(f"Unknown schema: {schema_name}") from exc

    def validate(self, document: dict[str, Any], schema_name: str) -> None:
        errors = sorted(
            self.validator(schema_name).iter_errors(document),
            key=lambda error: tuple(str(part) for part in error.absolute_path),
        )
        if errors:
            error = errors[0]
            location = "/" + "/".join(str(part) for part in error.absolute_path)
            raise ExecutionValidationError(
                f"{schema_name} schema violation at {location}: {error.message}"
            )


DEFAULT_SCHEMA_STORE = SchemaStore()


def validate_schema(document: dict[str, Any], schema_name: str | None = None) -> str:
    selected = schema_name or str(document.get("kind", ""))
    if selected not in EXECUTION_SCHEMAS:
        raise ExecutionValidationError(f"Unsupported execution document kind: {selected}")
    DEFAULT_SCHEMA_STORE.validate(document, selected)
    return selected


def judge_verdict_payload(result: dict[str, Any]) -> dict[str, Any] | None:
    validate_schema(result, "judge_result")
    payload = result["verdict_payload"]
    return payload if isinstance(payload, dict) else None
