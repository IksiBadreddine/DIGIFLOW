from __future__ import annotations

import importlib.metadata as metadata
import json
import platform
import sys
from pathlib import Path

PACKAGES = [
    "docling",
    "PyPDF2",
    "pypdf",
    "pytesseract",
    "Pillow",
    "openpyxl",
    "python-docx",
    "pandas",
    "reportlab",
    "easyocr",
    "torch",
    "camelot-py",
    "pdfplumber",
    "pdf2image",
]


def license_name(dist: metadata.Distribution) -> str | None:
    expression = dist.metadata.get("License-Expression")
    if expression:
        return expression
    classifiers = [value for value in dist.metadata.get_all("Classifier", []) if value.startswith("License ::")]
    return classifiers[0].removeprefix("License :: ") if classifiers else dist.metadata.get("License") or None


def main() -> None:
    rows = []
    for name in PACKAGES:
        try:
            dist = metadata.distribution(name)
            files = [f for f in (dist.files or []) if f]
            size = sum((dist.locate_file(f).stat().st_size for f in files if dist.locate_file(f).is_file()), 0)
            rows.append(
                {
                    "package": name,
                    "version": dist.version,
                    "license_metadata": license_name(dist),
                    "installed_size_mb": round(size / 1_000_000, 2),
                }
            )
        except metadata.PackageNotFoundError:
            rows.append({"package": name, "status": "not_installed"})
    experiment_root = Path(__file__).resolve().parents[1]
    models_root = experiment_root / "models"
    model_files = [path for path in models_root.rglob("*") if path.is_file()] if models_root.exists() else []
    model_size = sum(path.stat().st_size for path in model_files)
    model_licenses = {}
    for readme in models_root.rglob("README.md") if models_root.exists() else []:
        first_lines = readme.read_text(encoding="utf-8", errors="ignore").splitlines()[:5]
        model_licenses[str(readme.relative_to(models_root))] = first_lines
    mps = {}
    try:
        import torch

        mps = {"built": torch.backends.mps.is_built(), "available": torch.backends.mps.is_available()}
    except Exception as exc:
        mps = {"error": f"{type(exc).__name__}: {exc}"}
    result = {
        "python": sys.version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "mps": mps,
        "models": {
            "path": str(models_root),
            "size_mb": round(model_size / 1_000_000, 2),
            "readme_license_metadata": model_licenses,
        },
        "packages": rows,
    }
    output = experiment_root / "results" / "environment.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
