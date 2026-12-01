from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.documents.schemas import Domain
from app.modules.manufacturers.schemas import (
    ManufacturerCreate,
    ManufacturerOut,
    ManufacturerStatus,
    ManufacturerUpdate,
)
from app.modules.manufacturers.service import ManufacturerService

router = APIRouter(prefix="/manufacturers", tags=["manufacturers"])


def service(db: Session = Depends(get_db)) -> ManufacturerService:
    return ManufacturerService(db)


@router.post("", response_model=ManufacturerOut, status_code=201)
def create_manufacturer(data: ManufacturerCreate, request: Request, svc: ManufacturerService = Depends(service)):
    return svc.create(data, getattr(request.state, "request_id", None))


@router.get("")
def list_manufacturers(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: ManufacturerStatus = Query(ManufacturerStatus.ACTIVE),
    domain: Domain | None = None,
    search: str | None = None,
    svc: ManufacturerService = Depends(service),
):
    return svc.list(limit, offset, status=status.value, domain=domain.value if domain else None, search=search)


@router.get("/{manufacturer_id}", response_model=ManufacturerOut)
def get_manufacturer(manufacturer_id: str, svc: ManufacturerService = Depends(service)):
    return svc.get(manufacturer_id)


@router.patch("/{manufacturer_id}", response_model=ManufacturerOut)
def update_manufacturer(
    manufacturer_id: str,
    data: ManufacturerUpdate,
    request: Request,
    svc: ManufacturerService = Depends(service),
):
    return svc.update(manufacturer_id, data, getattr(request.state, "request_id", None))


@router.post("/{manufacturer_id}/archive", response_model=ManufacturerOut)
def archive_manufacturer(manufacturer_id: str, request: Request, svc: ManufacturerService = Depends(service)):
    return svc.archive(manufacturer_id, getattr(request.state, "request_id", None))


@router.get("/{manufacturer_id}/documents")
def manufacturer_documents(
    manufacturer_id: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    svc: ManufacturerService = Depends(service),
):
    return svc.documents(manufacturer_id, limit, offset)
