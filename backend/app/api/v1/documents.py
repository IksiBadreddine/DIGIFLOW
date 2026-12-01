from __future__ import annotations

from fastapi import APIRouter, File, UploadFile

from app.modules.documents.service import extract_document as extract_upload

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/extract")
async def extract_document(file: UploadFile = File(...)):  # noqa: B008
    result = extract_upload(await file.read(), file.filename or "document.pdf")
    return {
        "status": result.status.value,
        "text": result.full_text,
        "metadata": result.metadata.model_dump(),
        "extraction": result.model_dump(mode="json"),
    }
