from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from .schemas import ExtractionResult


class ExtractionError(RuntimeError):
    """A document could not be extracted by the selected engine."""


class ExtractorUnavailableError(ExtractionError):
    """The engine, runtime, artifacts or requested device is unavailable."""


class DocumentExtractor(ABC):
    """Stable port shared by extraction engines."""

    name: str

    @abstractmethod
    def supports(self, path: Path) -> bool:
        raise NotImplementedError

    @abstractmethod
    def extract(self, path: Path) -> ExtractionResult:
        raise NotImplementedError
