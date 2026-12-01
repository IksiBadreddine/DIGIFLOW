from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path

from ingestion.docx_ingestor import DocxIngestor
from ingestion.excel_ingestor import ExcelIngestor
from ingestion.image_ingestor import ImageIngestor
from ingestion.pdf_ingestor import PDFIngestor

from .normalization import _provenance
from .protocol import DocumentExtractor, ExtractionError
from .schemas import (
    Availability,
    ExtractionMetadata,
    ExtractionResult,
    ExtractionStatus,
    ImageResult,
    PageResult,
    SourceInfo,
    TableResult,
)

SUPPORTED_SUFFIXES = {".pdf", ".docx", ".xlsx", ".png", ".jpg", ".jpeg"}


class LegacyExtractor(DocumentExtractor):
    name = "legacy"

    def supports(self, path: Path) -> bool:
        return path.suffix.lower() in SUPPORTED_SUFFIXES

    def extract(self, path: Path) -> ExtractionResult:
        path = Path(path)
        if not path.is_file():
            raise ExtractionError("Le fichier à extraire est introuvable.")
        if not self.supports(path):
            raise ExtractionError(f"Format non supporté: {path.suffix.lower()}")
        ingestor = {
            ".pdf": PDFIngestor,
            ".docx": DocxIngestor,
            ".xlsx": ExcelIngestor,
            ".png": ImageIngestor,
            ".jpg": ImageIngestor,
            ".jpeg": ImageIngestor,
        }[path.suffix.lower()]()
        result = ingestor.ingest(str(path))
        if result.status.value == "failed":
            raise ExtractionError(result.error or "Échec de l'extraction historique.")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        page_count = result.metadata.page_count or (1 if result.full_text else 0)
        page = PageResult(number=1, text=result.full_text) if result.full_text else None
        tables = []
        for table in result.tables:
            raw_rows = table.get("rows", [])
            rows = [
                [str(value) for value in row.values()] if isinstance(row, dict) else [str(value) for value in row]
                for row in raw_rows
            ]
            tables.append(TableResult(rows=rows, headers=[str(value) for value in table.get("columns", [])]))
        images = [ImageResult() for _ in result.images]
        warnings = [
            "Le moteur legacy ne fournit pas systématiquement les coordonnées, pages ou la provenance structurée."
        ]
        return ExtractionResult(
            engine=self.name,
            status=ExtractionStatus.COMPLETED,
            source=SourceInfo(
                filename=path.name,
                media_type=mimetypes.guess_type(path.name)[0],
                sha256=digest,
                size_bytes=path.stat().st_size,
            ),
            metadata=ExtractionMetadata(
                title=result.metadata.title,
                author=result.metadata.author,
                page_count=page_count,
                language=result.metadata.language,
                extra=result.metadata.custom,
            ),
            full_text=result.full_text,
            pages=[page] if page else [],
            tables=tables,
            images=images,
            field_status={
                "text": Availability.PRESENT if result.full_text else Availability.ABSENT,
                "coordinates": Availability.UNSUPPORTED,
                "tables": Availability.PRESENT if tables else Availability.ABSENT,
                "images": Availability.PRESENT if images else Availability.ABSENT,
                "ocr": Availability.UNCERTAIN
                if path.suffix.lower() in {".png", ".jpg", ".jpeg"}
                else Availability.UNSUPPORTED,
            },
            warnings=warnings,
            provenance=_provenance(
                engine=self.name,
                engine_version=None,
                device_requested="cpu",
                device_used="cpu",
                artifacts_path=None,
                warnings=warnings,
            ),
        )
