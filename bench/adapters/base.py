from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from bench.dataset import GraphData
from bench.stats import Footprint, IngestResult


class GraphAdapter(ABC):
    key: str
    container_name: str | None = None

    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def wipe(self) -> None: ...

    @abstractmethod
    def setup_schema(self) -> list[str]:
        """Create indexes/constraints. Return a human-readable list of what was applied."""

    @abstractmethod
    def load(self, data: GraphData) -> IngestResult: ...

    @abstractmethod
    def execute(self, name: str, params: dict[str, Any] | None = None) -> Any:
        """Run a named catalog query and consume the result."""

    @abstractmethod
    def counts(self) -> dict[str, int]: ...

    @abstractmethod
    def footprint(self) -> Footprint: ...

    def ping(self) -> None:
        self.execute("network_floor")

    def spawn(self) -> "GraphAdapter":
        raise NotImplementedError
