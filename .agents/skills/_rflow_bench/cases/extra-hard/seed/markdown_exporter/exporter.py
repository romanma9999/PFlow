from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any


def render_markdown(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    """Render a padded Markdown pipe table."""
    raise NotImplementedError
