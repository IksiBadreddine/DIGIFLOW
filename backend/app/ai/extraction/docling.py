from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from config import Settings, get_settings

from .protocol import DocumentExtractor, ExtractionError, ExtractorUnavailableError
from .schemas import ExtractionResult

SUPPORTED_SUFFIXES = {".pdf", ".docx", ".xlsx", ".png", ".jpg", ".jpeg"}


class DoclingExtractor(DocumentExtractor):
    name = "docling"

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.project_dir = Path(__file__).resolve().parents[4]
        self.worker = Path(__file__).with_name("docling_worker.py")

    def supports(self, path: Path) -> bool:
        return path.suffix.lower() in SUPPORTED_SUFFIXES

    def _python(self) -> Path:
        configured = self.settings.extraction_docling_python
        if configured:
            candidate = Path(configured)
            if not candidate.is_absolute():
                candidate = self.project_dir / candidate
        else:
            candidate = self.project_dir / "experiments/document_extraction/.venv/bin/python"
        if not candidate.is_file():
            raise ExtractorUnavailableError("L'environnement Docling local est indisponible.")
        return candidate

    def _artifacts(self) -> Path:
        configured = self.settings.extraction_artifacts_path
        candidate = Path(configured) if configured else self.project_dir / "experiments/document_extraction/models"
        if not candidate.is_absolute():
            candidate = self.project_dir / candidate
        if not candidate.is_dir() or not any(candidate.iterdir()):
            raise ExtractorUnavailableError("Les artefacts Docling locaux sont absents.")
        return candidate

    def extract(self, path: Path) -> ExtractionResult:
        path = Path(path)
        if not path.is_file():
            raise ExtractionError("Le fichier à extraire est introuvable.")
        if not self.supports(path):
            raise ExtractionError(f"Format non supporté: {path.suffix.lower()}")
        command = [
            str(self._python()),
            "-m",
            "app.ai.extraction.docling_worker",
            str(path.resolve()),
            "--artifacts-path",
            str(self._artifacts()),
            "--device",
            self.settings.extraction_device,
        ]
        env = os.environ.copy()
        env.update(
            {
                "HF_HUB_OFFLINE": "1",
                "DOCLING_ALLOW_REMOTE_SERVICES": "0",
                "DOCLING_SERVICES_ENABLED": "0",
                "PYTHONPATH": str(self.project_dir / "backend"),
            }
        )
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.settings.extraction_timeout_seconds,
                env=env,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ExtractionError("Le délai d'extraction Docling est dépassé.") from exc
        if completed.returncode != 0:
            detail = completed.stderr.strip().splitlines()[-1:] or ["échec sans détail"]
            raise ExtractionError(f"Échec Docling: {detail[0][:300]}")
        try:
            return ExtractionResult.model_validate(json.loads(completed.stdout))
        except (json.JSONDecodeError, ValueError) as exc:
            raise ExtractionError("La sortie normalisée Docling est invalide.") from exc
