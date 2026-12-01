"""Local subprocess entrypoint for the isolated Docling environment.

The parent process receives only the normalized JSON contract; Docling objects never
cross the application boundary.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.metadata
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[3]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def main() -> int:  # pragma: no cover - executed by the isolated subprocess runtime
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--artifacts-path", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "mps", "auto"), default="cpu")
    args = parser.parse_args()
    if not args.path.is_file():
        raise FileNotFoundError("input document is not a regular file")
    if not args.artifacts_path.is_dir():
        raise RuntimeError("Docling artifacts_path is missing or not a directory")

    import torch

    requested = args.device
    used = requested
    warnings: list[str] = []
    if requested == "mps":
        try:
            if not torch.backends.mps.is_available():
                raise RuntimeError("MPS is unavailable")
            torch.zeros(1, device="mps")
        except RuntimeError:
            used = "cpu"
            warnings.append("MPS indisponible ; repli CPU contrôlé et journalisé.")
    elif requested == "auto":
        used = "mps" if torch.backends.mps.is_available() else "cpu"
        if used == "mps":
            try:
                torch.zeros(1, device="mps")
            except RuntimeError:
                used = "cpu"
                warnings.append("MPS non allouable ; repli CPU contrôlé et journalisé.")

    from docling.datamodel.accelerator_options import AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    from app.ai.extraction.normalization import normalize_docling_dict

    options = PdfPipelineOptions(
        artifacts_path=args.artifacts_path,
        enable_remote_services=False,
        accelerator_options=AcceleratorOptions(num_threads=4, device=used),
        do_table_structure=True,
        do_ocr=True,
    )
    with contextlib.redirect_stdout(sys.stderr):
        converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
        document = converter.convert(str(args.path)).document
    exported = document.export_to_dict()
    exported["_markdown"] = document.export_to_markdown()
    result = normalize_docling_dict(
        exported,
        source_path=args.path,
        engine_version=importlib.metadata.version("docling"),
        device_requested=requested,
        device_used=used,
        artifacts_path=str(args.artifacts_path),
        warnings=warnings,
    )
    sys.stdout.write(result.model_dump_json())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        sys.stderr.write(f"{type(exc).__name__}: {exc}\n")
        raise SystemExit(1) from exc
