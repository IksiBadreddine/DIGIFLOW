from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.documents.schemas import Domain
from app.modules.standards.schemas import (
    ClauseCreate,
    ClauseEvidenceCreate,
    ClauseEvidenceOut,
    ClauseList,
    ClauseOut,
    ClauseReferenceCreate,
    ClauseReferenceOut,
    ClauseUpdate,
    EditionCreate,
    EditionList,
    EditionOut,
    EditionUpdate,
    StandardCreate,
    StandardDocumentCreate,
    StandardDocumentOut,
    StandardList,
    StandardOut,
    StandardStatus,
    StandardUpdate,
)
from app.modules.standards.service import StandardService

router = APIRouter(prefix="/standards", tags=["standards"])


def service(db: Session = Depends(get_db)) -> StandardService:
    return StandardService(db)


@router.post("", response_model=StandardOut, status_code=201)
def create_standard(data: StandardCreate, request: Request, svc: StandardService = Depends(service)):
    return svc.create(data, getattr(request.state, "request_id", None))


@router.get("", response_model=StandardList)
def list_standards(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: StandardStatus = Query(StandardStatus.ACTIVE),
    domain: Domain | None = None,
    search: str | None = None,
    svc: StandardService = Depends(service),
):
    return svc.list(limit, offset, status=status.value, domain=domain.value if domain else None, search=search)


@router.get("/{standard_id}", response_model=StandardOut)
def get_standard(standard_id: str, svc: StandardService = Depends(service)):
    return svc.get(standard_id)


@router.patch("/{standard_id}", response_model=StandardOut)
def update_standard(standard_id: str, data: StandardUpdate, request: Request, svc: StandardService = Depends(service)):
    return svc.update(standard_id, data, getattr(request.state, "request_id", None))


@router.post("/{standard_id}/archive", response_model=StandardOut)
def archive_standard(standard_id: str, request: Request, svc: StandardService = Depends(service)):
    return svc.archive(standard_id, getattr(request.state, "request_id", None))


@router.post("/{standard_id}/editions", response_model=EditionOut, status_code=201)
def create_edition(standard_id: str, data: EditionCreate, request: Request, svc: StandardService = Depends(service)):
    return svc.create_edition(standard_id, data, getattr(request.state, "request_id", None))


@router.get("/{standard_id}/editions", response_model=EditionList)
def list_editions(
    standard_id: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    svc: StandardService = Depends(service),
):
    return svc.list_editions(standard_id, limit, offset)


@router.get("/editions/{edition_id}", response_model=EditionOut)
def get_edition(edition_id: str, svc: StandardService = Depends(service)):
    return svc.get_edition(edition_id)


@router.patch("/editions/{edition_id}", response_model=EditionOut)
def update_edition(edition_id: str, data: EditionUpdate, request: Request, svc: StandardService = Depends(service)):
    return svc.update_edition(edition_id, data, getattr(request.state, "request_id", None))


@router.post("/editions/{edition_id}/clauses", response_model=ClauseOut, status_code=201)
def create_clause(edition_id: str, data: ClauseCreate, request: Request, svc: StandardService = Depends(service)):
    return svc.create_clause(edition_id, data, getattr(request.state, "request_id", None))


@router.get("/editions/{edition_id}/clauses", response_model=ClauseList)
def list_clauses(
    edition_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    search: str | None = None,
    svc: StandardService = Depends(service),
):
    return svc.list_clauses(edition_id, limit, offset, search)


@router.post("/editions/{edition_id}/documents", response_model=StandardDocumentOut, status_code=201)
def add_document(
    edition_id: str, data: StandardDocumentCreate, request: Request, svc: StandardService = Depends(service)
):
    return svc.add_document(edition_id, data, getattr(request.state, "request_id", None))


@router.get("/editions/{edition_id}/documents", response_model=list[StandardDocumentOut])
def list_documents(edition_id: str, svc: StandardService = Depends(service)):
    return svc.documents(edition_id)


@router.get("/clauses/{clause_id}", response_model=ClauseOut)
def get_clause(clause_id: str, svc: StandardService = Depends(service)):
    return svc.get_clause(clause_id)


@router.patch("/clauses/{clause_id}", response_model=ClauseOut)
def update_clause(clause_id: str, data: ClauseUpdate, request: Request, svc: StandardService = Depends(service)):
    return svc.update_clause(clause_id, data, getattr(request.state, "request_id", None))


@router.post("/clauses/{clause_id}/evidence", response_model=ClauseEvidenceOut, status_code=201)
def add_evidence(clause_id: str, data: ClauseEvidenceCreate, request: Request, svc: StandardService = Depends(service)):
    return svc.add_evidence(clause_id, data, getattr(request.state, "request_id", None))


@router.get("/clauses/{clause_id}/evidence", response_model=list[ClauseEvidenceOut])
def list_evidence(clause_id: str, svc: StandardService = Depends(service)):
    return svc.evidence(clause_id)


@router.post("/clauses/{clause_id}/references", response_model=ClauseReferenceOut, status_code=201)
def add_reference(
    clause_id: str, data: ClauseReferenceCreate, request: Request, svc: StandardService = Depends(service)
):
    return svc.add_reference(clause_id, data, getattr(request.state, "request_id", None))


@router.get("/clauses/{clause_id}/references", response_model=list[ClauseReferenceOut])
def list_references(clause_id: str, svc: StandardService = Depends(service)):
    return svc.references(clause_id)
