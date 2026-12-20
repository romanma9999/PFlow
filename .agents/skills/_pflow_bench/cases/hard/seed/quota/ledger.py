from __future__ import annotations

from .config import QuotaConfig


class QuotaLedger:
    def __init__(self, config: QuotaConfig) -> None:
        self._remaining = config.validated_limits()

    def snapshot(self) -> dict[str, int]:
        return dict(self._remaining)

    def commit(self, remaining: dict[str, int]) -> None:
        raise NotImplementedError
