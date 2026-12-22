from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QuotaConfig:
    limits: dict[str, int]

    def validated_limits(self) -> dict[str, int]:
        raise NotImplementedError
