"""Mechanical criteria validation shared by planning, handoff and execution."""

import hashlib
import json
import re
from typing import Any

from rflow_project import PATHS
from .documents import DEFAULT_SCHEMA_STORE, ExecutionValidationError
from .evidence import canonical_digest

PLACEHOLDER_VALUE_RE = re.compile(
    r"^(?:tbd|todo|unknown|n/?a|none|not yet|<[^>]+>)$",
    re.IGNORECASE,
)
CRITERIA_LEDGER_SECTION = "Criteria Ledger"
JSON_FENCE_RE = re.compile(
    r"\A\s*```json\s*\r?\n(?P<body>.*?)\r?\n```\s*\Z",
    re.DOTALL,
)
LEVEL_2_HEADING_RE = re.compile(r"(?m)^##\s+")


def extract_section(text: str, heading: str) -> str:
    match = re.search(rf"(?mi)^##\s+{re.escape(heading)}\s*$", text)
    if not match:
        return ""
    next_match = LEVEL_2_HEADING_RE.search(text, match.end())
    return text[match.end() : next_match.start() if next_match else len(text)].strip()


def parse_criteria_ledger(
    text: str,
    label: str,
) -> tuple[dict[str, Any] | None, list[str]]:
    section = extract_section(text, CRITERIA_LEDGER_SECTION)
    if not section:
        return None, [f"{label}: missing '## {CRITERIA_LEDGER_SECTION}'"]
    match = JSON_FENCE_RE.fullmatch(section)
    if not match:
        return None, [
            f"{label}: '{CRITERIA_LEDGER_SECTION}' must contain exactly one "
            "fenced JSON object"
        ]
    try:
        ledger = json.loads(match.group("body"))
    except json.JSONDecodeError as exc:
        return None, [f"{label}: invalid criteria ledger JSON: {exc}"]
    if not isinstance(ledger, dict):
        return None, [f"{label}: criteria ledger must be a JSON object"]
    validator = DEFAULT_SCHEMA_STORE.validator("criteria_ledger")
    schema_errors = sorted(
        validator.iter_errors(ledger),
        key=lambda item: list(item.path),
    )
    if schema_errors:
        error = schema_errors[0]
        location = "$" + "".join(f"[{part!r}]" for part in error.path)
        return None, [
            f"{label}: criteria ledger schema failed at {location}: {error.message}"
        ]
    return ledger, validate_criteria_ledger_semantics(ledger, label)


def validate_criteria_ledger_semantics(
    ledger: dict[str, Any],
    label: str,
) -> list[str]:
    errors: list[str] = []
    criteria = ledger["criteria"]
    checks = ledger["checks"]
    criterion_ids = [item["criterion_id"] for item in criteria]
    check_ids = [item["check_id"] for item in checks]
    if len(criterion_ids) != len(set(criterion_ids)):
        errors.append(f"{label}: criteria ledger contains duplicate criterion_id values")
    if len(check_ids) != len(set(check_ids)):
        errors.append(f"{label}: criteria ledger contains duplicate check_id values")

    check_by_id = {item["check_id"]: item for item in checks}
    referenced: set[str] = set()
    for criterion in criteria:
        criterion_id = criterion["criterion_id"]
        missing = [
            check_id
            for check_id in criterion["check_ids"]
            if check_id not in check_by_id
        ]
        if missing:
            errors.append(
                f"{label}: criterion {criterion_id!r} references unknown checks: "
                + ", ".join(missing)
            )
            continue
        referenced.update(criterion["check_ids"])
        direct_checks = [
            check_by_id[check_id]
            for check_id in criterion["check_ids"]
            if check_by_id[check_id]["evidence_class"] == "direct"
        ]
        if not direct_checks:
            errors.append(f"{label}: criterion {criterion_id!r} requires at least one direct check")
            continue
        if (
            criterion["verification_horizon"] == "regression"
            and all(item["lifecycle"] == "run_scoped" or item["stage"] == "ci" for item in direct_checks)
        ):
            errors.append(
                f"{label}: regression criterion {criterion_id!r} requires direct "
                "protection that survives run-scoped cleanup"
            )
        if all(item["stage"] == "ci" for item in direct_checks):
            errors.append(
                f"{label}: criterion {criterion_id!r} requires direct evidence before "
                "the deferred CI gate"
            )

    orphaned = sorted(set(check_ids) - referenced)
    if orphaned:
        errors.append(
            f"{label}: criteria ledger contains checks not referenced by any criterion: "
            + ", ".join(orphaned)
        )

    for check in checks:
        if check["kind"] == "inspection" and check["lifecycle"] != "none":
            errors.append(
                f"{label}: inspection check {check['check_id']!r} must use lifecycle 'none'"
            )
        if check["stage"] == "ci" and check["lifecycle"] != "retained":
            errors.append(
                f"{label}: CI check {check['check_id']!r} must use lifecycle 'retained'"
            )

    for item_kind, items, fields in (
        (
            "criterion",
            criteria,
            ("source", "condition", "failure_action"),
        ),
        (
            "check",
            checks,
            ("procedure", "expected_observation", "failure_action"),
        ),
    ):
        id_field = "criterion_id" if item_kind == "criterion" else "check_id"
        for item in items:
            for field in fields:
                if not item[field].strip() or PLACEHOLDER_VALUE_RE.fullmatch(str(item[field]).strip()):
                    errors.append(
                        f"{label}: {item_kind} {item[id_field]!r} field "
                        f"{field!r} is unresolved"
                    )
    return errors


def assignment_projection(ledger: dict[str, Any]) -> dict[str, Any]:
    return {
        "criteria_ledger_sha256": canonical_digest(ledger),
        "acceptance_criteria": [
            {
                "id": item["criterion_id"],
                "source": item["source"],
                "text": item["condition"],
                "verification_horizon": item["verification_horizon"],
                "check_ids": item["check_ids"],
                "failure_action": item["failure_action"],
            }
            for item in ledger["criteria"]
        ],
        "required_checks": [
            {
                "id": item["check_id"],
                "kind": item["kind"],
                "procedure": item["procedure"],
                "expected_observation": item["expected_observation"],
                "evidence_class": item["evidence_class"],
                "stage": item["stage"],
                "lifecycle": item["lifecycle"],
                "failure_action": item["failure_action"],
            }
            for item in ledger["checks"]
        ],
        "run_scoped_check_ids": [
            item["check_id"]
            for item in ledger["checks"]
            if item["lifecycle"] == "run_scoped"
        ],
    }


def projection_ledger(projection):
    def rename(item, names):
        return {names.get(key, key): value for key, value in item.items()}

    return {
        "criteria": [rename(c, {"id": "criterion_id", "text": "condition"})
                     for c in projection["acceptance_criteria"]],
        "checks": [rename(c, {"id": "check_id"}) for c in projection["required_checks"]],
    }


def validate_projection(projection):
    ledger = projection_ledger(projection)
    DEFAULT_SCHEMA_STORE.validate(ledger, "criteria_ledger")
    errors = validate_criteria_ledger_semantics(ledger, "criteria_projection")
    if errors:
        raise ExecutionValidationError("; ".join(errors))
    digest = canonical_digest(ledger)
    if projection.get("criteria_ledger_sha256", digest) != digest:
        raise ExecutionValidationError("criteria_ledger_sha256 contradicts the projection")
    if "run_scoped_check_ids" in projection:
        scoped = {c["check_id"] for c in ledger["checks"] if c["lifecycle"] == "run_scoped"}
        if sorted(scoped) != sorted(projection["run_scoped_check_ids"]):
            raise ExecutionValidationError("run_scoped_check_ids must match run-scoped checks (run-scoped inventory)")
    return digest


def freeze_source(path, root, artifact_obligations=()):
    """Capture the planning owner's task, complete ledger and file identity once."""
    return load_source(path, root, artifact_obligations)[0]


def load_source(path, root, artifact_obligations=()):
    path = (root / path).resolve()
    if not path.is_relative_to(root):
        raise ExecutionValidationError("Plan escapes repository")
    try:
        data = path.read_bytes()
        text = data.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise ExecutionValidationError("Cannot read frozen plan") from exc
    ledger, errors = parse_criteria_ledger(text, str(path))
    task = extract_section(text, "Task Prompt")
    if not task:
        # Legacy plans may carry several separate sections. Keep their full scope.
        task = text.strip()
    if errors or not task:
        raise ExecutionValidationError("; ".join(errors) or "Missing plan text")
    relative = path.relative_to(root).as_posix()
    binding = {}
    prefix = PATHS["prompts"] + "/specexec/"
    if relative.startswith(prefix) and "/waves/" in relative:
        from speckit import Project, CheckFailure
        from rflow_config import read_mapping
        stage = relative[len(prefix):].split("/")[0]
        try:
            verified = Project(root).verify(stage)
            manifest = read_mapping(root / prefix / stage / "spec-execution-plan.yml")
            if relative not in manifest["files"] and path.name != "batch-index.md":
                raise ExecutionValidationError("Plan is not a verified wave copy")
            binding["stage_sha256"] = verified["stage_sha256"]
        except (OSError, KeyError, ValueError, CheckFailure) as exc:
            raise ExecutionValidationError("Restore or restage the reviewed specification") from exc
    return {
        **binding,
        "path": relative,
        "sha256": hashlib.sha256(data).hexdigest(),
        "task_sha256": canonical_digest(task),
        "ledger_sha256": canonical_digest(ledger),
        "artifacts_sha256": canonical_digest(list(artifact_obligations)),
    }, ledger


def check_source(assignment, run, ledger_digest=None):
    source = run["source"]
    if (assignment["run_folder"] != run["run_folder"]
            or assignment["run_id"] != run.get("run_id", run.get("batch_run_id"))
            or canonical_digest(assignment["task"]) != source["task_sha256"]
            or (ledger_digest or validate_projection(assignment)) != source["ledger_sha256"]
            or ("artifact_obligations" in assignment and
                canonical_digest(assignment["artifact_obligations"]) != source["artifacts_sha256"])):
        raise ExecutionValidationError("Assignment contradicts frozen task, ledger or artifact obligations")
