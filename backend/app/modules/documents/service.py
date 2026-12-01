from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.ai.extraction import ExtractorFactory
from app.ai.extraction.schemas import ExtractionResult, ExtractionStatus
from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from app.infrastructure.storage.minio_adapter import MinioStorage
from config import get_settings
from ingestion.schemas import DocumentStatus, DocumentType, ExtractedChunk, ExtractedDocument, ExtractedMetadata

from .models import Document, DocumentVersion
from .repository import DocumentRepository
from .schemas import DocumentUpdate

ALLOWED = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def extract_pdf(content: bytes, filename: str) -> ExtractedDocument:
    settings = get_settings()
    safe = Path(filename or "document.pdf").name
    if (
        not safe.lower().endswith(".pdf")
        or not content
        or len(content) > settings.max_file_size_mb * 1024 * 1024
        or not content.startswith(b"%PDF")
    ):
        raise ValidationAppError("Document PDF invalide ou non accepté.")
    path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(content)
            path = f.name
        normalized = extract_path(Path(path))
        return _legacy_result(normalized, Path(path))
    finally:
        if path:
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass


def extract_path(path: Path) -> ExtractionResult:
    """Extract a local file through the configured engine contract."""
    try:
        return ExtractorFactory().extract(Path(path))
    except Exception as exc:
        if isinstance(exc, ValidationAppError):
            raise
        raise ValidationAppError(str(exc)) from exc


def extract_document(content: bytes, filename: str) -> ExtractionResult:
    """Extract an accepted upload without persisting fragments or indexing it."""
    settings = get_settings()
    safe = Path(filename or "").name
    suffix = Path(safe).suffix.lower()
    if not safe or safe != filename or suffix not in ALLOWED:
        raise ValidationAppError("Nom ou format documentaire non accepté.")
    if not content or len(content) > settings.max_file_size_mb * 1024 * 1024:
        raise ValidationAppError("Taille de document invalide.")
    if suffix == ".pdf" and not content.startswith(b"%PDF"):
        raise ValidationAppError("Signature PDF invalide.")
    path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
            handle.write(content)
            path = handle.name
        return extract_path(Path(path))
    finally:
        if path:
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass


def _legacy_result(normalized: ExtractionResult, path: Path) -> ExtractedDocument:
    type_by_suffix = {
        ".pdf": DocumentType.PDF_SPEC,
        ".docx": DocumentType.OTHER,
        ".xlsx": DocumentType.EXCEL_BOQ,
        ".png": DocumentType.IMAGE,
        ".jpg": DocumentType.IMAGE,
        ".jpeg": DocumentType.IMAGE,
    }
    document_type = type_by_suffix.get(path.suffix.lower(), DocumentType.OTHER)
    chunks = [
        ExtractedChunk(
            id=f"{normalized.source.sha256[:16]}_page_{page.number}",
            content=page.text,
            metadata={"engine": normalized.engine, "sha256": normalized.source.sha256},
            page_number=page.number,
        )
        for page in normalized.pages
        if page.text
    ]
    if not chunks and normalized.full_text:
        chunks = [
            ExtractedChunk(
                id=f"{normalized.source.sha256[:16]}_full",
                content=normalized.full_text,
                metadata={"engine": normalized.engine, "sha256": normalized.source.sha256},
            )
        ]
    metadata = ExtractedMetadata(
        document_type=document_type,
        page_count=normalized.metadata.page_count,
        file_size=normalized.source.size_bytes,
        language=normalized.metadata.language,
        title=normalized.metadata.title,
        author=normalized.metadata.author,
        custom={"normalized_extraction": normalized.model_dump(mode="json")},
    )
    status = DocumentStatus.COMPLETED if normalized.status != ExtractionStatus.FAILED else DocumentStatus.FAILED
    return ExtractedDocument(
        id=normalized.source.sha256[:16],
        filename=normalized.source.filename,
        file_path=str(path),
        document_type=document_type,
        metadata=metadata,
        full_text=normalized.full_text,
        chunks=chunks,
        tables=[table.model_dump() for table in normalized.tables],
        images=[],
        status=status,
        error=normalized.error,
    )


def _version_out(v):
    from .schemas import VersionOut

    return VersionOut.model_validate(v, from_attributes=True)


def _document_out(db, d):
    versions = list(
        db.query(DocumentVersion).filter_by(document_id=d.id).order_by(DocumentVersion.version.desc()).limit(1)
    )
    from .schemas import DocumentOut

    return DocumentOut(
        id=d.id,
        logical_key=d.logical_key,
        manufacturer_id=d.manufacturer_id,
        current_version=_version_out(versions[0]) if versions else None,
        created_at=d.created_at,
    )


class DocumentService:
    def __init__(self, db: Session, storage: MinioStorage):
        self.db, self.storage = db, storage
        self.repo = DocumentRepository(db)

    def create(
        self,
        content,
        filename,
        *,
        title=None,
        description=None,
        category="OTHER",
        domains=None,
        language=None,
        manufacturer_id=None,
        request_id=None,
    ):
        safe = Path(filename or "").name
        suffix = Path(safe).suffix.lower()
        settings = get_settings()
        if not safe or safe != filename or suffix not in ALLOWED:
            raise ValidationAppError("Nom ou format documentaire non accepté.")
        if not content or len(content) > settings.max_file_size_mb * 1024 * 1024:
            raise ValidationAppError("Taille de document invalide.")
        if suffix == ".pdf" and not content.startswith(b"%PDF"):
            raise ValidationAppError("Signature PDF invalide.")
        if manufacturer_id:
            from app.modules.manufacturers.models import Manufacturer

            if not self.db.get(Manufacturer, manufacturer_id):
                raise NotFoundAppError("Fabricant introuvable")
        digest = hashlib.sha256(content).hexdigest()
        existing = self.db.query(DocumentVersion).filter_by(sha256=digest).first()
        if existing:
            raise ConflictAppError("Un fichier identique existe déjà.")
        logical = Path(safe).stem
        document = self.db.query(Document).filter_by(logical_key=logical).first()
        if not document:
            document = Document(logical_key=logical, manufacturer_id=manufacturer_id)
            self.db.add(document)
            self.db.flush()
            self.repo.audit(document.id, "DOCUMENT_CREATED", request_id)
        elif manufacturer_id:
            if document.manufacturer_id and document.manufacturer_id != manufacturer_id:
                raise ConflictAppError("Le document est déjà associé à un autre fabricant.")
            document.manufacturer_id = manufacturer_id
        current = (
            self.db.query(DocumentVersion)
            .filter_by(document_id=document.id)
            .order_by(DocumentVersion.version.desc())
            .first()
        )
        if current and current.sha256 == digest:
            raise ConflictAppError("Cette version existe déjà.")
        version_no = (current.version + 1) if current else 1
        key = f"documents/{document.id}/v{version_no}/{uuid4().hex}{suffix}"
        stored = None
        try:
            stored = self.storage.upload_bytes(content, key, ALLOWED[suffix])
            version = DocumentVersion(
                document_id=document.id,
                version=version_no,
                sha256=digest,
                filename=safe,
                mime_type=ALLOWED[suffix],
                size_bytes=len(content),
                storage_key=key,
                title=title,
                description=description,
                category=category,
                domains=domains or [],
                language=language,
                status="active",
            )
            self.db.add(version)
            self.repo.audit(document.id, "DOCUMENT_VERSION_CREATED", request_id)
            self.db.commit()
            self.db.refresh(version)
            return _document_out(self.db, document)
        except Exception:
            self.db.rollback()
            if stored:
                try:
                    self.storage.delete(key)
                except Exception:
                    pass
            raise

    def get(self, document_id):
        d = self.repo.get(document_id)
        if not d:
            raise NotFoundAppError("Document introuvable")
        return _document_out(self.db, d)

    def list(self, limit, offset, category=None, domain=None, status="active", search=None):
        rows, total = self.repo.active(limit, offset, category, domain, status, search)
        from .schemas import DocumentList

        return DocumentList(items=[_document_out(self.db, d) for d in rows], total=total, limit=limit, offset=offset)

    def update(self, document_id, data: DocumentUpdate, request_id=None):
        d = self.repo.get(document_id)
        if not d:
            raise NotFoundAppError("Document introuvable")
        v = (
            self.db.query(DocumentVersion)
            .filter_by(document_id=document_id)
            .order_by(DocumentVersion.version.desc())
            .first()
        )
        if not v:
            raise NotFoundAppError("Version introuvable")
        for k, val in data.model_dump(exclude_none=True).items():
            setattr(v, k, val.value if hasattr(val, "value") else val)
        self.repo.audit(document_id, "DOCUMENT_METADATA_UPDATED", request_id)
        self.db.commit()
        return _document_out(self.db, d)

    def download(self, document_id, version_id=None):
        d = self.repo.get(document_id)
        if not d:
            raise NotFoundAppError("Document introuvable")
        q = self.db.query(DocumentVersion).filter_by(document_id=document_id)
        v = q.filter_by(id=version_id).first() if version_id else q.order_by(DocumentVersion.version.desc()).first()
        if not v:
            raise NotFoundAppError("Version introuvable")
        return v, self.storage.download_bytes(v.storage_key)

    def archive(self, document_id, request_id=None):
        d = self.repo.get(document_id)
        if not d:
            raise NotFoundAppError("Document introuvable")
        versions = self.repo.versions(document_id)
        from datetime import datetime, timezone

        for v in versions:
            v.status = "archived"
            v.archived_at = datetime.now(timezone.utc)
        self.repo.audit(document_id, "DOCUMENT_ARCHIVED", request_id)
        self.db.commit()
        return _document_out(self.db, d)
