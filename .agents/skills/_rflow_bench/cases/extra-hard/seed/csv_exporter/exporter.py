from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, TextIO


def write_csv(rows: Iterable[Mapping[str, Any]], stream: TextIO) -> None:
    """Write rows to the supplied text stream."""
    raise NotImplementedError
