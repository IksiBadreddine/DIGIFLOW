from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import ConflictAppError
from app.infrastructure.storage.minio_adapter import MinioStorage
from app.modules.documents.schemas import Category, DocumentUpdate, Domain
from app.modules.documents.service import DocumentService
from app.modules.ingestion.schemas import IngestionEnqueue
from app.modules.ingestion.service import IngestionService
from config import get_settings

router = APIRouter(prefix="/documents", tags=["document-library"])
logger = logging.getLogger(__name__)


def service(db: Session = Depends(get_db)):
    return DocumentService(db, MinioStorage())


def _enqueue_after_upload(svc: DocumentService, document_id: str, version_id: str) -> None:
    if not get_settings().ingestion_auto_enqueue:
        return
    try:
        IngestionService(svc.db).enqueue(IngestionEnqueue(document_version_id=version_id))
    except Exception:
        logger.exception("ingestion_auto_enqueue_failed", extra={"document_id": document_id})


@router.post("", status_code=201)
async def create_document(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(None),
    description: str | None = Form(None),
    category: Category = Form(Category.OTHER),
    domains: list[Domain] = Form(default=[]),
    language: str | None = Form(None),
    manufacturer_id: str | None = Form(None),
    svc: DocumentService = Depends(service),
):
    result = svc.create(
        await file.read(),
        file.filename or "",
        title=title,
        description=description,
        category=category.value,
        domains=[d.value for d in domains],
        language=language,
        manufacturer_id=manufacturer_id,
        request_id=getattr(request.state, "request_id", None),
    )
    if result.current_version:
        # Upload success must not be turned into a failed HTTP request because an
        # optional asynchronous queue is temporarily unavailable.
        _enqueue_after_upload(svc, result.id, result.current_version.id)
    return result


@router.get("")
def list_documents(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    category: Category | None = None,
    domain: Domain | None = None,
    status: str = Query("active", pattern="^(active|archived)$"),
    search: str | None = None,
    svc: DocumentService = Depends(service),
):
    return svc.list(
        limit, offset, category.value if category else None, domain.value if domain else None, status, search
    )


@router.get("/{document_id}")
def get_document(document_id: str, svc: DocumentService = Depends(service)):
    return svc.get(document_id)


@router.patch("/{document_id}")
def update_document(document_id: str, data: DocumentUpdate, request: Request, svc: DocumentService = Depends(service)):
    return svc.update(document_id, data, getattr(request.state, "request_id", None))


@router.get("/{document_id}/download")
def download_document(document_id: str, svc: DocumentService = Depends(service)):
    version, content = svc.download(document_id)
    return Response(
        content=content,
        media_type=version.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{version.filename}"',
            "X-Content-SHA256": version.sha256,
        },
    )


@router.get("/{document_id}/versions")
def list_versions(document_id: str, svc: DocumentService = Depends(service)):
    svc.get(document_id)
    return svc.repo.versions(document_id)


@router.post("/{document_id}/versions", status_code=201)
async def create_version(
    document_id: str,
    request: Request,
    file: UploadFile = File(...),
    svc: DocumentService = Depends(service),
):
    result = svc.create(await file.read(), file.filename or "", request_id=getattr(request.state, "request_id", None))
    if result.id != document_id:
        raise ConflictAppError("Le fichier ne correspond pas au document demandé.")
    if result.current_version:
        _enqueue_after_upload(svc, result.id, result.current_version.id)
    return result


@router.get("/{document_id}/versions/{version_id}/download")
def download_version(document_id: str, version_id: str, svc: DocumentService = Depends(service)):
    version, content = svc.download(document_id, version_id)
    return Response(
        content=content,
        media_type=version.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{version.filename}"',
            "X-Content-SHA256": version.sha256,
        },
    )


@router.post("/{document_id}/archive")
def archive_document(document_id: str, request: Request, svc: DocumentService = Depends(service)):
    return svc.archive(document_id, getattr(request.state, "request_id", None))
