from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from app.infrastructure.storage.minio_adapter import StoredObject
from app.modules.documents.models import DocumentBase, DocumentVersion
from app.modules.documents.schemas import DocumentUpdate
from app.modules.documents.service import DocumentService


class MemoryStorage:
    def __init__(self):
        self.objects = {}
        self.deleted = []
        self.fail_upload = False
        self.fail_delete = False

    def upload_bytes(self, data, key, content_type=None):
        if self.fail_upload:
            raise RuntimeError("storage unavailable")
        self.objects[key] = data
        import hashlib

        return StoredObject(key, len(data), hashlib.sha256(data).hexdigest(), content_type)

    def download_bytes(self, key):
        return self.objects[key]

    def delete(self, key):
        self.deleted.append(key)
        if self.fail_delete:
            raise RuntimeError("cleanup unavailable")
        self.objects.pop(key, None)


@pytest.fixture
def service():
    engine = create_engine("sqlite:///:memory:")
    DocumentBase.metadata.create_all(engine)
    session = Session(engine)
    storage = MemoryStorage()
    yield DocumentService(session, storage), session, storage
    session.close()


def test_validation_rejects_empty_unsafe_extension_and_fake_pdf(service):
    svc, _, _ = service
    for content, name in [(b"", "x.pdf"), (b"x", "../x.pdf"), (b"x", "x.exe"), (b"not pdf", "x.pdf")]:
        with pytest.raises(ValidationAppError):
            svc.create(content, name)


@pytest.mark.parametrize(
    "filename",
    ["brief.docx", "matrix.xlsx", "scan.png", "photo.jpeg", "photo.jpg"],
)
def test_supported_non_pdf_formats_are_accepted(service, filename):
    svc, _, _ = service
    created = svc.create(b"binary document payload", filename)
    assert created.current_version.filename == filename


def test_create_deduplicate_and_version(service):
    svc, db, storage = service
    first = svc.create(b"%PDF first", "catalog.pdf", title="first")
    assert first.current_version.version == 1
    with pytest.raises(ConflictAppError):
        svc.create(b"%PDF first", "catalog.pdf")
    # A referenced object must never be deleted during deduplication handling.
    assert storage.deleted == []
    second = svc.create(b"%PDF second", "catalog.pdf")
    assert second.id == first.id
    assert second.current_version.version == 2
    assert len(db.query(DocumentVersion).all()) == 2


def test_metadata_list_filter_download_and_archive(service):
    svc, _, storage = service
    created = svc.create(b"%PDF payload", "network.pdf", category="TENDER_DOCUMENT", domains=["NETWORKING"])
    updated = svc.update(created.id, DocumentUpdate(title="Updated", language="fra"), "req-1")
    assert updated.id == created.id
    listed = svc.list(10, 0, category="TENDER_DOCUMENT", domain="NETWORKING", search="network")
    assert listed.total == 1
    version, payload = svc.download(created.id)
    assert payload == b"%PDF payload"
    assert version.storage_key in storage.objects
    archived = svc.archive(created.id, "req-2")
    assert archived.current_version.status == "archived"
    assert svc.list(10, 0).total == 0
    assert svc.list(10, 0, status="archived").total == 1


def test_not_found_paths(service):
    svc, _, _ = service
    with pytest.raises(NotFoundAppError):
        svc.get("missing")
    with pytest.raises(NotFoundAppError):
        svc.update("missing", DocumentUpdate())
    with pytest.raises(NotFoundAppError):
        svc.download("missing")
    with pytest.raises(NotFoundAppError):
        svc.archive("missing")
    created = svc.create(b"%PDF existing", "existing.pdf")
    with pytest.raises(NotFoundAppError):
        svc.download(created.id, "missing-version")


def test_upload_failure_rolls_back_and_compensates(service):
    svc, db, storage = service
    storage.fail_delete = False
    storage.fail_upload = True
    with pytest.raises(RuntimeError):
        svc.create(b"%PDF failure", "failure.pdf")
    assert db.query(DocumentVersion).count() == 0
    storage.fail_upload = False
    original_commit = db.commit

    def failing_commit():
        raise RuntimeError("sql failure")

    db.commit = failing_commit
    with pytest.raises(RuntimeError):
        svc.create(b"%PDF sql failure", "sql-failure.pdf")
    db.commit = original_commit
    assert storage.deleted


def test_cleanup_failure_does_not_hide_original_error(service):
    svc, db, storage = service
    original_commit = db.commit
    db.commit = lambda: (_ for _ in ()).throw(RuntimeError("sql failure"))
    storage.fail_delete = True
    with pytest.raises(RuntimeError, match="sql failure"):
        svc.create(b"%PDF cleanup", "cleanup.pdf")
    db.commit = original_commit
