from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from typing import Any


def iter_jsonl(records: Iterable[Mapping[str, Any]]) -> Iterator[str]:
    """Yield normalized compact JSON lines."""
    raise NotImplementedError
