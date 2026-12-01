"""Run the existing local smoke tests without LLM calls or persistent test output.

This is a Sprint 0 runner, not a replacement for a proper regression suite.
Run with .venv/bin/python scripts/check_baseline.py. A failed check exits nonzero.
"""

import ast
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TESTS = {
    "backend/tests/test_ingestion.py": (
        "test_pdf", "test_excel", "test_image", "test_standard",
    ),
    "backend/tests/test_ocr.py": ("test_ocr",),
    "backend/test_docx.py": ("test_docx_generation",),
    "backend/tests/test_settings.py": (
        "test_settings_reads_and_parses_environment",
        "test_ollama_does_not_require_openai_key",
        "test_openai_requires_key_only_when_llm_is_openai",
        "test_embedding_provider_has_its_own_requirement",
        "test_secret_is_not_exposed_by_repr",
    ),
}


def deny_network(event, args):
    if event == "socket.connect":
        raise RuntimeError("Network disabled for offline baseline checks")


def main():
    # Do not load a local secret file or use a real database in these smoke tests.
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    os.environ.pop("OPENAI_API_KEY", None)
    os.environ.pop("CHROMA_OPENAI_API_KEY", None)
    os.environ["DATABASE_URL"] = "postgresql://example:placeholder@127.0.0.1:1/audit"
    sys.addaudithook(deny_network)
    sys.path.insert(0, str(ROOT / "backend"))
    results = []

    sources = [ROOT / "main.py", *sorted((ROOT / "backend").rglob("*.py"))]
    sources = [p for p in sources if not {".venv", "venv", "__pycache__"} & set(p.parts)]
    syntax_errors = []
    for path in sources:
        try:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (SyntaxError, UnicodeError) as exc:
            syntax_errors.append({"file": str(path.relative_to(ROOT)), "error": type(exc).__name__})
    results.append({"check": "application_python_syntax", "files": len(sources),
                    "status": "fail" if syntax_errors else "pass", "errors": syntax_errors})

    previous = Path.cwd()
    try:
        with tempfile.TemporaryDirectory(prefix="digiflow-baseline-") as work:
            os.chdir(work)
            for relative_path, names in TESTS.items():
                try:
                    spec = importlib.util.spec_from_file_location(Path(relative_path).stem, ROOT / relative_path)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                except Exception as exc:
                    # Report only exception types: dependency errors may contain configuration.
                    for name in names:
                        results.append({"check": f"{relative_path}::{name}",
                                        "status": "blocked", "error": type(exc).__name__})
                    continue
                for name in names:
                    try:
                        returned = getattr(module, name)()
                        if name == "test_docx_generation":
                            from docx import Document
                            generated = Document("test_output.docx")
                            if generated.paragraphs[0].text != "TEST DOCX":
                                raise AssertionError("Missing test title")
                        result = {"check": f"{relative_path}::{name}",
                                  "status": "fail" if returned is False else "pass"}
                        if name == "test_image":
                            result["limitation"] = "May pass using fallback text; does not verify OCR quality."
                    except Exception as exc:
                        result = {"check": f"{relative_path}::{name}",
                                  "status": "fail", "error": type(exc).__name__}
                    results.append(result)
    finally:
        os.chdir(previous)

    print(json.dumps({"python": sys.version.split()[0], "network": "disabled",
                      "results": results}, ensure_ascii=False, indent=2))
    return 1 if any(r["status"] != "pass" for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
