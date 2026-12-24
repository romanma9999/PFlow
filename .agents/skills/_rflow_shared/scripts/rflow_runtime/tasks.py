"""Read the finalized Markdown once, without interpreting task intent."""
import hashlib
import json
import re
from pathlib import Path

from .documents import ExecutionValidationError


def headings(text):
    """Level-two headings outside Markdown code fences, with source offsets."""
    fence = None
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if fence:
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = None
        elif match := re.match(r"^ {0,3}(`{3,}|~{3,})", line):
            fence = match[1]
        elif match := re.match(r"^##[ \t]+(.+)", line):
            yield match[1].strip().casefold(), offset, offset + len(line)
        offset += len(line)


def extract_section(text, heading):
    start = None
    for name, pos, end in headings(text):
        if start is not None:
            return text[start:pos].strip()
        if name == heading.casefold():
            start = end
    return "" if start is None else text[start:].strip()


def read_prompt(root, reference):
    if not isinstance(reference, dict) or set(reference) != {"path", "sha256"} or not isinstance(reference["path"], str):
        raise ExecutionValidationError("Expected finalized prompt path and sha256")
    path = Path(reference["path"])
    try:
        target = (root / path).resolve()
        if path.is_absolute() or ".." in path.parts or not target.is_relative_to(root):
            raise ExecutionValidationError("finalized prompt path escapes repository")
        data = target.read_bytes()
        if hashlib.sha256(data).hexdigest() != reference["sha256"]:
            raise ExecutionValidationError("finalized prompt digest mismatch")
        return data.decode("utf-8")
    except (OSError, UnicodeError, ValueError) as exc:
        raise ExecutionValidationError("Cannot read finalized prompt") from exc


def validate_task(task, criteria):
    """Compare stable IDs and conditions, leaving concrete checks to the planner."""
    required = ("objective", "scope boundaries", "definition of done", "verification")
    names = [name for name, _, _ in headings(task)]
    for name in required:
        if names.count(name) != 1 or not extract_section(task, name):
            raise ExecutionValidationError(f"Expected one nonempty finalized prompt section: {name}")
    expected = {item["id"]: item["text"] for item in criteria}
    for name in required[2:]:
        items = {}
        for line in extract_section(task, name).splitlines():
            if not line.strip():
                continue
            match = re.fullmatch(r"- ([A-Za-z0-9][A-Za-z0-9._-]{0,127}): (.+)", line)
            if not match or not match[2].strip() or match[1] in items:
                raise ExecutionValidationError(f"Expected unique '- ID: text' entries in {name}")
            items[match[1]] = match[2]
        if items.keys() != expected.keys() or (name == required[2] and items != expected):
            raise ExecutionValidationError(f"Finalized prompt {name} contradicts criteria projection")


def plan_task(text, root, criteria):
    sections = list(headings(text))
    starts = [end for name, _, end in sections if name == "task prompt"]
    stops = [pos for name, pos, _ in sections if name == "criteria ledger"]
    if len(starts) != 1 or len(stops) != 1 or starts[0] >= stops[0]:
        raise ExecutionValidationError("Expected one Task Prompt before one Criteria Ledger")
    body = text[starts[0]:stops[0]].strip()
    if not body:
        raise ExecutionValidationError("Empty Task Prompt")
    if body.startswith(("```", "~~~")):
        match = re.fullmatch(r"(`{3,}|~{3,})(rflow-task-ref|rflow-task|markdown|md)?\r?\n(.*?)\r?\n\1", body, re.S)
        if not match:
            raise ExecutionValidationError("Malformed Task Prompt fence")
        task = match[3]
        if match[2] == "rflow-task-ref":
            try:
                task = read_prompt(root, json.loads(task))
            except ValueError as exc:
                raise ExecutionValidationError("Invalid Task Prompt reference") from exc
    elif not list(headings(body)):
        # Legacy prose plans still carry an explicit Task Prompt.
        return body
    else:
        task = body
    validate_task(task, criteria)
    return task
