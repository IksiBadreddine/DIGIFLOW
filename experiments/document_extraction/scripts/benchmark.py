from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
EXPERIMENT = Path(__file__).resolve().parents[1]
CORPUS = EXPERIMENT / "corpus" / "generated"
sys.path.insert(0, str(ROOT))


def _rss_mb() -> float:
    import psutil

    return psutil.Process().memory_info().rss / (1024 * 1024)


def _run_with_peak(extractor: Any, path: Path) -> tuple[dict[str, Any], float]:
    peak = [_rss_mb()]
    stop = threading.Event()

    def sample() -> None:
        while not stop.is_set():
            peak[0] = max(peak[0], _rss_mb())
            stop.wait(0.02)

    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    try:
        result = extractor(path)
    finally:
        stop.set()
        sampler.join()
    return result, peak[0]


def _historical(path: Path) -> dict[str, Any]:
    """Use the historical format adapters without its optional LLM side effect."""
    suffix = path.suffix.lower()
    text = ""
    pages: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []
    if suffix == ".pdf":
        from PyPDF2 import PdfReader

        reader = PdfReader(str(path))
        for number, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text() or ""
            pages.append({"page": number, "text": page_text, "bbox": None})
            text += page_text + "\n"
    elif suffix == ".docx":
        from docx import Document

        doc = Document(str(path))
        text = "\n".join(p.text for p in doc.paragraphs)
        for table in doc.tables:
            rows = [[cell.text for cell in row.cells] for row in table.rows]
            tables.append({"page": None, "headers": rows[0] if rows else [], "rows": rows[1:]})
            text += "\n" + "\n".join(" | ".join(row) for row in rows)
    elif suffix == ".xlsx":
        from openpyxl import load_workbook

        workbook = load_workbook(path, data_only=True)
        for sheet in workbook.worksheets:
            rows = [["" if value is None else str(value) for value in row] for row in sheet.iter_rows(values_only=True)]
            rows = [row for row in rows if any(row)]
            tables.append({"sheet": sheet.title, "headers": rows[0] if rows else [], "rows": rows[1:]})
            text += f"\n=== Feuille: {sheet.title} ===\n" + "\n".join(" | ".join(row) for row in rows)
    elif suffix in {".png", ".jpg", ".jpeg"}:
        from PIL import Image

        image = Image.open(path)
        images.append({"page": 1, "width": image.width, "height": image.height})
        try:
            import pytesseract

            text = pytesseract.image_to_string(image, lang="fra+eng")
        except Exception as exc:
            text = f"[OCR unavailable: {type(exc).__name__}]"
    else:
        raise ValueError(f"unsupported extension: {suffix}")
    return {"text": text, "pages": pages, "tables": tables, "images": images, "coordinates": False}


def _docling(path: Path, device: str = "cpu") -> dict[str, Any]:
    if device == "mps":
        import torch

        if not torch.backends.mps.is_available():
            raise RuntimeError("MPS is not available in the isolated Docling environment")
        try:
            torch.zeros(1, device="mps")
        except RuntimeError as exc:
            raise RuntimeError("MPS tensor allocation failed in the isolated Docling environment") from exc

    from docling.datamodel.accelerator_options import AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions(
        artifacts_path=os.environ.get("DOCLING_ARTIFACTS_PATH"),
        enable_remote_services=False,
        accelerator_options=AcceleratorOptions(num_threads=4, device=device),
        do_table_structure=True,
        do_ocr=True,
    )
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
    result = converter.convert(str(path))
    document = result.document
    text = document.export_to_markdown()
    exported = document.export_to_dict()
    pages: list[dict[str, Any]] = []
    for page_no, page in (exported.get("pages") or {}).items():
        pages.append({"page": page_no, "text": str(page), "bbox": page.get("size") if isinstance(page, dict) else None})
    tables: list[dict[str, Any]] = []
    for table in exported.get("tables") or []:
        tables.append({"page": None, "headers": [], "rows": table})
    images = [{"page": None} for _ in exported.get("pictures", [])]
    return {"text": text, "pages": pages, "tables": tables, "images": images, "coordinates": bool(pages)}


def _quality(name: str, extracted: dict[str, Any], expected: dict[str, Any]) -> dict[str, Any]:
    text = extracted.get("text", "")
    markers = expected.get("markers", [])
    values = expected.get("values", [])
    marker_hits = [marker for marker in markers if marker.lower() in text.lower()]
    value_hits = [value for value in values if value.lower() in text.lower()]
    positions = [text.lower().find(marker.lower()) for marker in markers if marker.lower() in text.lower()]
    return {
        "file": name,
        "marker_recall": len(marker_hits) / len(markers) if markers else None,
        "value_recall": len(value_hits) / len(values) if values else None,
        "markers_found": marker_hits,
        "values_found": value_hits,
        "reading_order_ok": positions == sorted(positions),
        "page_count_extracted": len(extracted.get("pages", [])),
        "table_count_extracted": len(extracted.get("tables", [])),
        "image_count_extracted": len(extracted.get("images", [])),
        "coordinates_present": extracted.get("coordinates", False),
    }


def run(engine: str, output: Path, device: str = "cpu") -> None:
    expected = json.loads((EXPERIMENT / "corpus" / "expected.json").read_text(encoding="utf-8"))
    # Only the ten declared benchmark fixtures are inputs.  Auxiliary images
    # embedded in the scanned/diagram PDFs are not separate corpus cases.
    files = sorted(CORPUS / name for name in expected)
    extractor = _historical if engine == "historical" else lambda path: _docling(path, device=device)
    records: list[dict[str, Any]] = []
    for path in files:
        for phase in ("cold", "hot"):
            start = time.perf_counter()
            try:
                extracted, peak_rss = _run_with_peak(extractor, path)
                status = "completed"
                error = None
            except Exception as exc:  # benchmark records failures instead of hiding them
                extracted = {"text": "", "pages": [], "tables": [], "images": [], "coordinates": False}
                peak_rss = _rss_mb()
                status = "failed"
                error = f"{type(exc).__name__}: {exc}"
            duration = time.perf_counter() - start
            records.append(
                {
                    "engine": engine,
                    "device": device if engine == "docling" else None,
                    "file": path.name,
                    "phase": phase,
                    "status": status,
                    "error": error,
                    "duration_seconds": round(duration, 6),
                    "peak_rss_mb": round(peak_rss, 3),
                    "quality": _quality(path.name, extracted, expected.get(path.name, {})),
                    "text_sample": extracted.get("text", "")[:1000],
                }
            )
    invalid = EXPERIMENT / "corpus" / "invalid.pdf"
    invalid.write_bytes(b"not a PDF")
    try:
        start = time.perf_counter()
        try:
            extractor(invalid)
            status, error = "completed", None
        except Exception as exc:
            status, error = "failed", f"{type(exc).__name__}: {exc}"
        records.append(
            {
                "engine": engine,
                "device": device if engine == "docling" else None,
                "file": invalid.name,
                "phase": "cold",
                "status": status,
                "error": error,
                "duration_seconds": round(time.perf_counter() - start, 6),
            }
        )
    finally:
        invalid.unlink(missing_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({"engine": engine, "records": records}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"engine={engine} records={len(records)} output={output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=["historical", "docling"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=["cpu", "mps", "auto"], default="cpu")
    args = parser.parse_args()
    run(args.engine, args.output, device=args.device)
