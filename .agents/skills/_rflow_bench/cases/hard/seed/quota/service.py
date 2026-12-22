from __future__ import annotations

from .ledger import QuotaLedger


class QuotaError(ValueError):
    def __init__(self, message: str, deficits: dict[str, int] | None = None) -> None:
        super().__init__(message)
        self.deficits = deficits or {}


def reserve_batch(ledger: QuotaLedger, requests: list[tuple[str, int]]) -> dict[str, object]:
    raise NotImplementedError
