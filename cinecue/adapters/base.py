from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from cinecue.models import ShowRecord


class MonitorAdapter(ABC):
    @abstractmethod
    def fetch_shows(self, config: dict[str, Any], date_code: str) -> list[ShowRecord]:
        raise NotImplementedError
