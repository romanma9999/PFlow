"""Dependency-free loader for the strict YAML subset used by rflow metadata."""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass
from typing import Any


class YamlSubsetError(ValueError):
    """Raised for unsupported or malformed rflow YAML."""


@dataclass(frozen=True)
class Line:
    indent: int
    text: str
    number: int


def _strip_comment(raw: str) -> str:
    quote: str | None = None
    escaped = False
    for index, char in enumerate(raw):
        if escaped:
            escaped = False
            continue
        if char == "\\" and quote == '"':
            escaped = True
            continue
        if char in {"'", '"'}:
            quote = None if quote == char else (char if quote is None else quote)
            continue
        if char == "#" and quote is None and (index == 0 or raw[index - 1].isspace()):
            return raw[:index].rstrip()
    return raw.rstrip()


def _lines(text: str) -> list[Line]:
    result: list[Line] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        if "\t" in raw:
            raise YamlSubsetError(f"line {number}: tabs are unsupported")
        value = _strip_comment(raw)
        if not value.strip() or value.lstrip().startswith("---"):
            continue
        stripped = value.lstrip(" ")
        if stripped.startswith(("&", "*", "!", "|", ">")):
            raise YamlSubsetError(f"line {number}: advanced YAML is unsupported")
        result.append(Line(len(value) - len(stripped), stripped, number))
    return result


def _split_inline(raw: str) -> list[str]:
    values: list[str] = []
    start = 0
    quote: str | None = None
    depth = 0
    for index, char in enumerate(raw):
        if char in {"'", '"'}:
            quote = None if quote == char else (char if quote is None else quote)
        elif quote is None:
            if char in "[{":
                depth += 1
            elif char in "]}":
                depth -= 1
            elif char == "," and depth == 0:
                values.append(raw[start:index].strip())
                start = index + 1
    values.append(raw[start:].strip())
    return values


def _scalar(raw: str, number: int) -> Any:
    value = raw.strip()
    if not value:
        raise YamlSubsetError(f"line {number}: missing scalar")
    if value.startswith(("&", "*", "!", "|", ">")):
        raise YamlSubsetError(f"line {number}: advanced YAML is unsupported")
    lowered = value.lower()
    if lowered in {"null", "~"}:
        return None
    if lowered in {"true", "false"}:
        return lowered == "true"
    if re.fullmatch(r"-?(?:0|[1-9]\d*)", value):
        return int(value)
    if value.startswith("[") and value.endswith("]"):
        content = value[1:-1].strip()
        return [] if not content else [_scalar(item, number) for item in _split_inline(content)]
    if value.startswith("{") and value.endswith("}"):
        content = value[1:-1].strip()
        result: dict[str, Any] = {}
        if not content:
            return result
        for item in _split_inline(content):
            key, separator, child = item.partition(":")
            if not separator:
                raise YamlSubsetError(f"line {number}: malformed inline mapping")
            key = str(_scalar(key, number))
            if key in result:
                raise YamlSubsetError(f"line {number}: duplicate key {key!r}")
            result[key] = _scalar(child, number)
        return result
    if value[0:1] in {"'", '"'}:
        try:
            return ast.literal_eval(value)
        except (SyntaxError, ValueError) as exc:
            raise YamlSubsetError(f"line {number}: invalid quoted scalar") from exc
    return value


def _mapping_entry(text: str, number: int) -> tuple[str, str]:
    key, separator, value = text.partition(":")
    key = key.strip()
    if not separator or not key:
        raise YamlSubsetError(f"line {number}: expected key: value")
    if any(char in key for char in "[]{}&*!|>"):
        raise YamlSubsetError(f"line {number}: unsupported mapping key")
    return key, value.strip()


def _parse_block(lines: list[Line], start: int, indent: int) -> tuple[Any, int]:
    if start >= len(lines) or lines[start].indent != indent:
        raise YamlSubsetError("invalid indentation")
    sequence = lines[start].text == "-" or lines[start].text.startswith("- ")
    container: Any = [] if sequence else {}
    index = start
    while index < len(lines):
        line = lines[index]
        if line.indent < indent:
            break
        if line.indent > indent:
            raise YamlSubsetError(f"line {line.number}: unexpected indentation")
        is_item = line.text == "-" or line.text.startswith("- ")
        if is_item != sequence:
            raise YamlSubsetError(f"line {line.number}: cannot mix mapping and sequence")

        if sequence:
            content = line.text[1:].strip()
            if not content:
                if index + 1 >= len(lines) or lines[index + 1].indent <= indent:
                    raise YamlSubsetError(f"line {line.number}: empty sequence item")
                child, index = _parse_block(lines, index + 1, lines[index + 1].indent)
                container.append(child)
                continue
            if ":" not in content:
                container.append(_scalar(content, line.number))
                index += 1
                continue
            key, raw_value = _mapping_entry(content, line.number)
            item: dict[str, Any] = {}
            if raw_value:
                item[key] = _scalar(raw_value, line.number)
                index += 1
            elif index + 1 < len(lines) and lines[index + 1].indent > indent:
                child, index = _parse_block(lines, index + 1, lines[index + 1].indent)
                item[key] = child
            else:
                item[key] = {}
                index += 1
            while index < len(lines) and lines[index].indent > indent:
                child, next_index = _parse_block(lines, index, lines[index].indent)
                if not isinstance(child, dict):
                    raise YamlSubsetError(
                        f"line {lines[index].number}: item continuation must be a mapping"
                    )
                duplicates = set(item) & set(child)
                if duplicates:
                    raise YamlSubsetError(
                        f"line {lines[index].number}: duplicate key {sorted(duplicates)[0]!r}"
                    )
                item.update(child)
                index = next_index
            container.append(item)
            continue

        key, raw_value = _mapping_entry(line.text, line.number)
        if key in container:
            raise YamlSubsetError(f"line {line.number}: duplicate key {key!r}")
        if raw_value:
            container[key] = _scalar(raw_value, line.number)
            index += 1
        elif index + 1 < len(lines) and lines[index + 1].indent > indent:
            child, index = _parse_block(lines, index + 1, lines[index + 1].indent)
            container[key] = child
        else:
            container[key] = {}
            index += 1
    return container, index


def safe_load(text: str) -> Any:
    """Load JSON or the supported deterministic YAML subset."""

    stripped = text.strip()
    if not stripped:
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    parsed_lines = _lines(text)
    if not parsed_lines:
        return None
    if parsed_lines[0].indent != 0:
        raise YamlSubsetError(f"line {parsed_lines[0].number}: root must not be indented")
    value, index = _parse_block(parsed_lines, 0, 0)
    if index != len(parsed_lines):
        raise YamlSubsetError(f"line {parsed_lines[index].number}: trailing content")
    return value
