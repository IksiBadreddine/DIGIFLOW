"""Run one local extraction with remote model/network access disabled."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("DOCLING_ALLOW_REMOTE_SERVICES", "0")
os.environ.setdefault("DOCLING_SERVICES_ENABLED", "0")

fixture = Path(__file__).resolve().parents[1] / "corpus" / "generated" / "01_simple_native.pdf"
artifacts = Path(__file__).resolve().parents[1] / "models"
try:
    from docling.datamodel.accelerator_options import AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions(
        artifacts_path=artifacts,
        enable_remote_services=False,
        accelerator_options=AcceleratorOptions(num_threads=4, device="cpu"),
    )
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
    result = converter.convert(str(fixture))
    print(
        {
            "status": "completed",
            "text_length": len(result.document.export_to_markdown()),
            "artifacts_path": str(artifacts),
        }
    )
except Exception as exc:
    print({"status": "blocked", "error": f"{type(exc).__name__}: {exc}"})
    raise SystemExit(2) from exc
