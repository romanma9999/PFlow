"""Common document identity and Markdown handling."""
from collections import deque
import hashlib
import json
import re


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(document):
    return sha(json.dumps(document, sort_keys=True, separators=(",", ":")).encode())


def markdown(text, *, include_openers=False):
    """Ignore comments and fenced examples without changing source line numbers."""
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    fence = None
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = None
            continue
        block = re.match(r"(`{3,}|~{3,})", line)
        if block:
            fence = block[1]
            if include_openers:
                yield number, line
            continue
        yield number, line
    if fence:
        raise ValueError("Unclosed Markdown fence")


def closure(edges, seeds):
    result = set(seeds)
    queue = deque(sorted(result))
    while queue:
        for other in edges.get(queue.popleft(), ()):
            if other not in result:
                result.add(other)
                queue.append(other)
    return sorted(result)
