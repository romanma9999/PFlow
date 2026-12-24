from __future__ import annotations

import argparse
import copy
import fnmatch
import hashlib
import json
import os
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence


SCRIPT_DIR = Path(__file__).resolve().parent
SHARED_SCRIPTS = SCRIPT_DIR.parents[1] / "_rflow_shared" / "scripts"
if str(SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SHARED_SCRIPTS))

from rflow_project import PATHS
from execution_runtime import (  # noqa: E402
    DEFAULT_SCHEMA_STORE,
    ExecutionValidationError,
    SchemaStore,
    RFLOW_FORMAT_CHECKER,
    canonical_json_bytes,
    file_digest,
    read_json,
    validate_document,
    validate_transition,
)


REGISTRY_PATH = ".agents/skills/reditjson/rflow_json_registry.json"
ENGINE_INSTANCE_ID = uuid.uuid4().hex


class ReditjsonError(RuntimeError):
    def __init__(self, message: str, *, code: str = "reditjson_error", exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


@dataclass(frozen=True)
class RepoPath:
    absolute: Path
    relative: str


@dataclass(frozen=True)
class Classification:
    type_id: str
    protected: bool
    schema_name: str | None
    allowed_operations: tuple[str, ...]


@dataclass(frozen=True)
class OperationResult:
    returncode: int
    result: dict[str, Any]

    def as_dict(self, request_id: str | None = None) -> dict[str, Any]:
        value = {"returncode": self.returncode, "result": self.result}
        if request_id is not None:
            value["id"] = request_id
        return value


@dataclass(frozen=True)
class BatchResult:
    returncode: int
    results: list[dict[str, Any]]
    requested: int
    stopped_early: bool

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.returncode == 0,
            "returncode": self.returncode,
            "requested": self.requested,
            "completed": len(self.results),
            "stopped_early": self.stopped_early,
            "results": self.results,
            "engine_instance_id": ENGINE_INSTANCE_ID,
        }


def resolve_repo_root(raw: str | Path | None) -> Path:
    root = Path(raw or os.getcwd()).resolve()
    if not root.is_dir() or not (root / ".git").exists():
        raise ReditjsonError(f"Repository root is invalid: {root}", code="repo_root")
    return root


def resolve_inside_repo(repo_root: Path, raw: str, *, allow_missing_file: bool = False) -> RepoPath:
    path = Path(raw)
    if not path.is_absolute():
        path = repo_root / path
    resolved = path.resolve(strict=False)
    try:
        relative = resolved.relative_to(repo_root).as_posix()
    except ValueError as exc:
        raise ReditjsonError("JSON path escapes the repository", code="path_escape") from exc
    if not allow_missing_file and not resolved.is_file():
        raise ReditjsonError(f"JSON file does not exist: {relative}", code="missing_file")
    return RepoPath(resolved, relative)


def _load_registry(repo_root: Path) -> dict[str, Any]:
    registry = read_json(repo_root / REGISTRY_PATH)
    entries = registry.get("entries")
    if registry.get("kind") != "rflow_json_registry" or not isinstance(entries, list):
        raise ReditjsonError("JSON registry is malformed", code="registry")
    return registry


def classify_path(repo_root: Path, relative: str) -> Classification:
    prefix = PATHS["prompts"] + "/"
    if relative.startswith(prefix):
        relative = "prompts/" + relative[len(prefix):]
    registry = _load_registry(repo_root)
    entries = sorted(registry["entries"], key=lambda item: int(item.get("priority", 100)))
    for entry in entries:
        pattern = entry.get("file_pattern")
        if isinstance(pattern, str) and fnmatch.fnmatchcase(relative, pattern):
            return Classification(
                type_id=str(entry["type_id"]),
                protected=bool(entry.get("protected", False)),
                schema_name=entry.get("schema_name"),
                allowed_operations=tuple(entry.get("allowed_operations", [])),
            )
    if relative.startswith("prompts/") and "/runs/" in relative and relative.endswith(".json"):
        return Classification("unknown_execution_json", True, None, ("classify", "get", "exists", "validate"))
    default = registry["default_policy"]["generic_json"]
    return Classification(
        "generic_json",
        False,
        None,
        tuple(default["allowed_operations"]),
    )


def _pointer_parts(pointer: str) -> list[str]:
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise ReditjsonError("JSON pointer must be empty or start with /", code="pointer")
    return [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]


def get_pointer(value: Any, pointer: str) -> Any:
    current = value
    for part in _pointer_parts(pointer):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            raise ReditjsonError(f"JSON pointer does not exist: {pointer}", code="missing_pointer")
    return current


def set_pointer(value: Any, pointer: str, new_value: Any, *, append: bool = False) -> Any:
    parts = _pointer_parts(pointer)
    if not parts:
        return copy.deepcopy(new_value)
    result = copy.deepcopy(value)
    current = result
    for part in parts[:-1]:
        if isinstance(current, dict):
            if part not in current:
                current[part] = {}
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            raise ReditjsonError(f"Cannot traverse JSON pointer: {pointer}", code="pointer")
    leaf = parts[-1]
    if append:
        target = current.get(leaf) if isinstance(current, dict) else None
        if not isinstance(target, list):
            raise ReditjsonError("Append target must be an array", code="append_target")
        target.append(copy.deepcopy(new_value))
    elif isinstance(current, dict):
        current[leaf] = copy.deepcopy(new_value)
    elif isinstance(current, list) and leaf.isdigit() and int(leaf) < len(current):
        current[int(leaf)] = copy.deepcopy(new_value)
    else:
        raise ReditjsonError(f"Cannot set JSON pointer: {pointer}", code="pointer")
    return result


def merge_patch(target: Any, patch: Any) -> Any:
    if not isinstance(patch, dict):
        return copy.deepcopy(patch)
    result = copy.deepcopy(target) if isinstance(target, dict) else {}
    for key, value in patch.items():
        if value is None:
            result.pop(key, None)
        else:
            result[key] = merge_patch(result.get(key), value)
    return result


def _atomic_write(path: Path, value: Any, request_id: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f".{path.name}.{request_id}.tmp"
    try:
        with temporary.open("xb") as handle:
            handle.write(canonical_json_bytes(value))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _path_in_scope(path: Path, roots: Iterable[Path]) -> bool:
    for root in roots:
        if path == root:
            return True
        try:
            path.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def replace_document(
    *,
    repo_root: Path,
    target: str,
    document: Any,
    expected_digest: str,
    request_id: str,
    scope_roots: Sequence[Path],
    schema_store: SchemaStore = DEFAULT_SCHEMA_STORE,
) -> dict[str, Any]:
    if not isinstance(request_id, str) or len(request_id) < 12:
        raise ReditjsonError("Replacement requires a deterministic request ID", code="request_id")
    if expected_digest != "absent" and (
        not isinstance(expected_digest, str)
        or len(expected_digest) != 64
        or any(character not in "0123456789abcdef" for character in expected_digest)
    ):
        raise ReditjsonError("Expected digest must be absent or lowercase SHA-256", code="precondition")
    path = resolve_inside_repo(repo_root, target, allow_missing_file=True)
    roots = tuple(root.resolve() for root in scope_roots)
    if not _path_in_scope(path.absolute, roots):
        raise ReditjsonError("Target is outside the immutable execution-owner scope", code="owner_scope")
    classification = classify_path(repo_root, path.relative)
    try:
        if classification.schema_name:
            schema_store.validate(document, classification.schema_name)
        if classification.protected:
            if not isinstance(document, dict):
                raise ExecutionValidationError("Protected execution JSON must be an object")
            validate_document(document, repo_root=repo_root)
    except ExecutionValidationError as exc:
        raise ReditjsonError(str(exc), code="validation") from exc
    desired_bytes = canonical_json_bytes(document)
    desired_digest = hashlib.sha256(desired_bytes).hexdigest()
    current_digest = file_digest(path.absolute) if path.absolute.is_file() else "absent"
    if current_digest == desired_digest:
        return {
            "ok": True,
            "operation": "replace",
            "target": path.relative,
            "sha256": desired_digest,
            "request_id": request_id,
            "replayed": True,
        }
    if current_digest != expected_digest:
        raise ReditjsonError(
            f"Digest precondition failed: expected {expected_digest}, observed {current_digest}",
            code="precondition",
        )
    operation = None
    if classification.protected and document.get("kind") in ("execution_run", "batch_run"):
        try:
            previous = read_json(path.absolute) if current_digest != "absent" else None
            if previous:
                schema_store.validate(previous, document["kind"])
            operation = validate_transition(previous, document, repo_root)
        except ExecutionValidationError as exc:
            raise ReditjsonError(str(exc), code="transition") from exc
    _atomic_write(path.absolute, document, request_id)
    if file_digest(path.absolute) != desired_digest:
        raise ReditjsonError("Atomic replacement digest verification failed", code="publication")
    return {
        "ok": True,
        "operation": "replace",
        "target": path.relative,
        "sha256": desired_digest,
        "request_id": request_id,
        "replayed": False,
        **({"authorized": operation} if operation else {}),
    }


def _parse_value(args: argparse.Namespace, repo_root: Path) -> Any:
    if args.value_json is not None:
        try:
            return json.loads(args.value_json)
        except json.JSONDecodeError as exc:
            raise ReditjsonError(f"Invalid --value-json: {exc}", code="value") from exc
    return json.loads(resolve_inside_repo(repo_root, args.value_file).absolute.read_text(encoding="utf-8"))


def _operation_result(operation: str, target: RepoPath, classification: Classification, **extra: Any) -> dict[str, Any]:
    return {
        "ok": True,
        "operation": operation,
        "target": target.relative,
        "classification": {
            "type_id": classification.type_id,
            "protected": classification.protected,
            "schema_name": classification.schema_name,
        },
        "engine_instance_id": ENGINE_INSTANCE_ID,
        **extra,
    }


def run_operation(args: argparse.Namespace) -> dict[str, Any]:
    repo_root = resolve_repo_root(args.repo_root)
    allow_missing = args.command == "init"
    target = resolve_inside_repo(repo_root, args.file, allow_missing_file=allow_missing)
    classification = classify_path(repo_root, target.relative)
    if args.command not in classification.allowed_operations:
        raise ReditjsonError(
            f"Operation {args.command} is not allowed for {classification.type_id}",
            code="operation_forbidden",
        )
    if args.command == "classify":
        return _operation_result(args.command, target, classification)
    if args.command == "exists":
        if args.pointer is None:
            exists = target.absolute.exists()
        else:
            try:
                get_pointer(read_json(target.absolute), args.pointer)
                exists = True
            except (ExecutionValidationError, ReditjsonError):
                exists = False
        return _operation_result(args.command, target, classification, value=exists)
    document = read_json(target.absolute) if target.absolute.is_file() else None
    if args.command == "get":
        value = document if args.pointer is None else get_pointer(document, args.pointer)
        return _operation_result(args.command, target, classification, value=value)
    if args.command == "validate":
        if classification.schema_name:
            DEFAULT_SCHEMA_STORE.validate(document, classification.schema_name)
        if classification.protected:
            validate_document(document, repo_root=repo_root)
        return _operation_result(args.command, target, classification, valid=True)
    if classification.protected:
        raise ReditjsonError("Protected JSON mutation requires its resident execution owner", code="owner_worker_required")
    if args.command == "init":
        if target.absolute.exists():
            raise ReditjsonError("Init target already exists", code="target_exists")
        changed = _parse_value(args, repo_root)
    elif args.command == "format":
        changed = document
    elif args.command == "set":
        changed = set_pointer(document, args.pointer, _parse_value(args, repo_root))
    elif args.command == "append":
        changed = set_pointer(document, args.pointer, _parse_value(args, repo_root), append=True)
    elif args.command == "patch":
        patch = json.loads(resolve_inside_repo(repo_root, args.patch_file).absolute.read_text(encoding="utf-8"))
        changed = merge_patch(document, patch)
    else:
        raise ReditjsonError(f"Unsupported operation: {args.command}", code="operation")
    if not args.dry_run:
        _atomic_write(target.absolute, changed, uuid.uuid4().hex)
    return _operation_result(
        args.command,
        target,
        classification,
        changed=changed != document,
        dry_run=args.dry_run,
        value=changed,
    )


def _add_common(parser: argparse.ArgumentParser, *, pointer: bool = False) -> None:
    parser.add_argument("--repo-root", default=os.getcwd())
    parser.add_argument("--file", required=True)
    parser.add_argument("--json", action="store_true", dest="json_output")
    parser.add_argument("--dry-run", action="store_true")
    if pointer:
        parser.add_argument("--pointer")


def build_parser(*, include_batch: bool = True) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="reditjson", description="Repository-local JSON mechanics")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("classify", "validate", "format"):
        _add_common(commands.add_parser(name))
    for name in ("get", "exists"):
        _add_common(commands.add_parser(name), pointer=True)
    init = commands.add_parser("init")
    _add_common(init)
    group = init.add_mutually_exclusive_group(required=True)
    group.add_argument("--value-json")
    group.add_argument("--value-file")
    for name in ("set", "append"):
        command = commands.add_parser(name)
        _add_common(command)
        command.add_argument("--pointer", required=True)
        group = command.add_mutually_exclusive_group(required=True)
        group.add_argument("--value-json")
        group.add_argument("--value-file")
    patch = commands.add_parser("patch")
    _add_common(patch)
    patch.add_argument("--patch-file", required=True)
    if include_batch:
        batch = commands.add_parser("batch")
        batch.add_argument("--repo-root", default=os.getcwd())
        batch.add_argument("--request-file", required=True)
        batch.add_argument("--continue-on-error", action="store_true")
        batch.add_argument("--json", action="store_true", dest="json_output")
    return parser


def execute(argv: Sequence[str]) -> OperationResult:
    try:
        args = build_parser(include_batch=False).parse_args(list(argv))
        return OperationResult(0, run_operation(args))
    except (ReditjsonError, ExecutionValidationError, SystemExit) as exc:
        if isinstance(exc, SystemExit):
            exc = ReditjsonError("Invalid operation arguments", code="arguments")
        return OperationResult(
            getattr(exc, "exit_code", 2),
            {"ok": False, "issues": [{"code": getattr(exc, "code", "validation"), "message": str(exc)}]},
        )


def batch_operation_specs(operations: Any) -> list[tuple[str, list[str]]]:
    if not isinstance(operations, list) or not operations:
        raise ReditjsonError("Batch operations must be a non-empty array", code="batch")
    result: list[tuple[str, list[str]]] = []
    seen: set[str] = set()
    for operation in operations:
        if not isinstance(operation, dict):
            raise ReditjsonError("Batch operation must be an object", code="batch")
        request_id = operation.get("id")
        arguments = operation.get("argv")
        if not isinstance(request_id, str) or not request_id or request_id in seen:
            raise ReditjsonError("Batch operation IDs must be unique non-empty strings", code="batch")
        if not isinstance(arguments, list) or not arguments or any(not isinstance(value, str) for value in arguments):
            raise ReditjsonError("Batch argv must be a non-empty string array", code="batch")
        if arguments[0] == "batch":
            raise ReditjsonError("Nested batches are not supported", code="batch")
        seen.add(request_id)
        result.append((request_id, list(arguments)))
    return result


def execute_batch(operations: Any, *, repo_root: str | Path, fail_fast: bool = True) -> BatchResult:
    root = resolve_repo_root(repo_root)
    specs = batch_operation_specs(operations)
    results: list[dict[str, Any]] = []
    returncode = 0
    for request_id, arguments in specs:
        if "--repo-root" not in arguments:
            arguments.extend(["--repo-root", str(root)])
        operation = execute(arguments)
        results.append(operation.as_dict(request_id))
        if operation.returncode and returncode == 0:
            returncode = operation.returncode
        if operation.returncode and fail_fast:
            break
    return BatchResult(returncode, results, len(specs), len(results) < len(specs))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "batch":
        try:
            request = read_json(resolve_inside_repo(resolve_repo_root(args.repo_root), args.request_file).absolute)
            batch = execute_batch(
                request.get("operations"),
                repo_root=args.repo_root,
                fail_fast=not args.continue_on_error and bool(request.get("fail_fast", True)),
            )
            print(json.dumps(batch.as_dict(), sort_keys=True))
            return batch.returncode
        except (ReditjsonError, ExecutionValidationError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}))
            return 2
    result = execute(sys.argv[1:] if argv is None else argv)
    print(json.dumps(result.result, sort_keys=True))
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
