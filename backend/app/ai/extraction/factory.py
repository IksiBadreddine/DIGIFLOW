from __future__ import annotations

import logging
from pathlib import Path

from config import Settings, get_settings

from .docling import DoclingExtractor
from .legacy import LegacyExtractor
from .protocol import DocumentExtractor, ExtractionError, ExtractorUnavailableError
from .schemas import ExtractionResult

logger = logging.getLogger(__name__)


class ExtractorFactory:
    """Select the configured engine and apply only controlled fallbacks."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    def build(self, engine: str | None = None) -> DocumentExtractor:
        selected = engine or self.settings.extraction_engine
        if selected == "docling":
            return DoclingExtractor(self.settings)
        if selected == "legacy":
            return LegacyExtractor()
        raise ExtractorUnavailableError(f"Moteur d'extraction inconnu: {selected}")

    def extract(self, path: Path) -> ExtractionResult:
        primary = self.build()
        try:
            return primary.extract(path)
        except ExtractionError as exc:
            device = self.settings.extraction_device
            if (
                isinstance(primary, DoclingExtractor)
                and device == "mps"
                and self.settings.extraction_allow_cpu_fallback
                and "MPS" in str(exc)
            ):
                logger.warning("docling_mps_unavailable_cpu_fallback", extra={"reason": str(exc)[:200]})
                cpu_settings = self.settings.model_copy(update={"extraction_device": "cpu"})
                result = DoclingExtractor(cpu_settings).extract(path)
                result.warnings.append("MPS indisponible ; extraction relancée sur CPU.")
                result.provenance.device_requested = "mps"
                result.provenance.device_used = "cpu"
                return result
            if isinstance(primary, DoclingExtractor) and self.settings.extraction_fallback_legacy:
                logger.warning("docling_unavailable_legacy_fallback", extra={"reason": str(exc)[:200]})
                result = LegacyExtractor().extract(path)
                result.warnings.append("Docling indisponible ; repli legacy contrôlé.")
                return result
            raise
