from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from typing import Any

from .schemas import (
    Availability,
    BoundingBox,
    ExtractionMetadata,
    ExtractionProvenance,
    ExtractionResult,
    ExtractionStatus,
    ImageResult,
    PageResult,
    SourceInfo,
    TableCell,
    TableResult,
    TextBlock,
)


def _bbox(value: dict[str, Any] | None) -> BoundingBox | None:
    if not value or not all(key in value for key in ("l", "t", "r", "b")):
        return None
    return BoundingBox(
        left=float(value["l"]),
        top=float(value["t"]),
        right=float(value["r"]),
        bottom=float(value["b"]),
        origin=str(value.get("coord_origin", "BOTTOMLEFT")),
    )


def _provenance(
    *,
    engine: str,
    engine_version: str | None,
    device_requested: str,
    device_used: str,
    artifacts_path: str | None,
    warnings: list[str],
) -> ExtractionProvenance:
    return ExtractionProvenance(
        engine=engine,
        engine_version=engine_version,
        model_versions={
            "layout": "ds4sd/docling-layout-heron (local artifact)",
            "table": "TableFormer (local artifact)",
            "ocr": "RapidOCR (local artifact)",
        },
        device_requested=device_requested,
        device_used=device_used,
        artifacts_path=artifacts_path,
        remote_services_disabled=True,
        extraction_config={"warnings_count": len(warnings)},
    )


def normalize_docling_dict(
    document: dict[str, Any],
    *,
    source_path: Path,
    engine_version: str | None,
    device_requested: str,
    device_used: str,
    artifacts_path: str | None,
    warnings: list[str] | None = None,
) -> ExtractionResult:
    warnings = list(warnings or [])
    source_path = Path(source_path)
    digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    origin = document.get("origin") or {}
    media_type = origin.get("mimetype") or mimetypes.guess_type(source_path.name)[0]
    pages_data = document.get("pages") or {}
    page_map: dict[int, PageResult] = {}
    for key, page in pages_data.items():
        number = int(page.get("page_no", key))
        size = page.get("size") or {}
        page_map[number] = PageResult(
            number=number,
            width=size.get("width"),
            height=size.get("height"),
        )

    blocks_by_page: dict[int, list[TextBlock]] = {}
    for item in document.get("texts") or []:
        text = str(item.get("text") or "")
        if not text:
            continue
        provenance = item.get("prov") or [{}]
        first = provenance[0] if provenance else {}
        page_number = first.get("page_no")
        block = TextBlock(
            text=text,
            kind=str(item.get("label") or "text"),
            page_number=page_number,
            level=item.get("level"),
            bbox=_bbox(first.get("bbox")),
        )
        if page_number:
            blocks_by_page.setdefault(int(page_number), []).append(block)
    for page_number, blocks in blocks_by_page.items():
        page = page_map.setdefault(page_number, PageResult(number=page_number))
        page.blocks.extend(blocks)
        page.text = "\n".join(block.text for block in blocks)

    tables: list[TableResult] = []
    for table in document.get("tables") or []:
        provenance = (table.get("prov") or [{}])[0]
        data = table.get("data") or {}
        cells: list[TableCell] = []
        headers: list[str] = []
        rows: dict[int, dict[int, str]] = {}
        for raw in data.get("table_cells") or []:
            row = int(raw.get("start_row_offset_idx", 0))
            column = int(raw.get("start_col_offset_idx", 0))
            text = str(raw.get("text") or "")
            cells.append(
                TableCell(
                    row=row,
                    column=column,
                    text=text,
                    row_span=int(raw.get("row_span", 1)),
                    column_span=int(raw.get("col_span", 1)),
                    is_header=bool(raw.get("column_header") or raw.get("row_header")),
                    page_number=provenance.get("page_no"),
                    bbox=_bbox(raw.get("bbox")),
                )
            )
            rows.setdefault(row, {})[column] = text
            if raw.get("column_header"):
                headers.append(text)
        row_values = [
            [columns.get(index, "") for index in range(max(columns.keys(), default=-1) + 1)]
            for _, columns in sorted(rows.items())
        ]
        if headers and row_values and row_values[0] == headers:
            row_values = row_values[1:]
        tables.append(
            TableResult(
                page_number=provenance.get("page_no"),
                headers=headers,
                rows=row_values,
                cells=cells,
                bbox=_bbox(provenance.get("bbox")),
            )
        )

    images: list[ImageResult] = []
    for picture in document.get("pictures") or []:
        provenance = (picture.get("prov") or [{}])[0]
        images.append(
            ImageResult(
                page_number=provenance.get("page_no"),
                bbox=_bbox(provenance.get("bbox")),
            )
        )

    pages = [page_map[number] for number in sorted(page_map)]
    full_text = str(document.get("_markdown") or "").strip()
    if not full_text:
        full_text = "\n\n".join(page.text for page in pages if page.text)
    table_text = "\n".join(
        " | ".join(row) for table in tables for row in ([table.headers] if table.headers else []) + table.rows
    )
    if table_text:
        full_text = f"{full_text}\n\n{table_text}".strip()
    if not full_text:
        full_text = "\n".join(str(item.get("text") or "") for item in document.get("texts") or [])
    field_status = {
        "text": Availability.PRESENT if full_text else Availability.ABSENT,
        "coordinates": Availability.PRESENT
        if any(block.bbox for page in pages for block in page.blocks)
        else Availability.ABSENT,
        "tables": Availability.PRESENT if tables else Availability.ABSENT,
        "images": Availability.PRESENT if images else Availability.ABSENT,
        "ocr": Availability.UNCERTAIN,
    }
    return ExtractionResult(
        engine="docling",
        status=ExtractionStatus.COMPLETED,
        source=SourceInfo(
            filename=source_path.name,
            media_type=media_type,
            sha256=digest,
            size_bytes=source_path.stat().st_size,
        ),
        metadata=ExtractionMetadata(page_count=len(pages), extra={"origin": origin}),
        full_text=full_text,
        pages=pages,
        tables=tables,
        images=images,
        field_status=field_status,
        warnings=warnings,
        provenance=_provenance(
            engine="docling",
            engine_version=engine_version,
            device_requested=device_requested,
            device_used=device_used,
            artifacts_path=artifacts_path,
            warnings=warnings,
        ),
    )
