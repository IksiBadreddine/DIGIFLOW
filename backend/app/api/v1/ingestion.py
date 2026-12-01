from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.ingestion.schemas import (
    ArtifactOut,
    FragmentOut,
    IngestionEnqueue,
    JobListOut,
    JobOut,
    RunOut,
)
from app.modules.ingestion.service import IngestionService

router = APIRouter(prefix="/ingestion/jobs", tags=["ingestion"])


def service(db: Session = Depends(get_db)) -> IngestionService:
    return IngestionService(db)


@router.post("", status_code=202, response_model=JobOut)
def enqueue_job(request: IngestionEnqueue, svc: IngestionService = Depends(service)):
    job, _created = svc.enqueue(request)
    return job


@router.get("", response_model=JobListOut)
def list_jobs(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str | None = Query(default=None),
    document_version_id: str | None = Query(default=None),
    svc: IngestionService = Depends(service),
):
    items, total = svc.list(limit, offset, status=status, document_version_id=document_version_id)
    return JobListOut(
        items=[JobOut.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: str, svc: IngestionService = Depends(service)):
    return svc.get(job_id)


@router.post("/{job_id}/retry", status_code=202, response_model=JobOut)
def retry_job(job_id: str, svc: IngestionService = Depends(service)):
    return svc.retry(job_id)


@router.post("/{job_id}/cancel", status_code=202, response_model=JobOut)
def cancel_job(job_id: str, svc: IngestionService = Depends(service)):
    return svc.cancel(job_id)


@router.get("/{job_id}/result", response_model=RunOut)
def get_result(job_id: str, svc: IngestionService = Depends(service)):
    return svc.run(job_id)


@router.get("/{job_id}/fragments", response_model=list[FragmentOut])
def list_fragments(job_id: str, svc: IngestionService = Depends(service)):
    return svc.fragments(job_id)


@router.get("/{job_id}/artifacts", response_model=list[ArtifactOut])
def list_artifacts(job_id: str, svc: IngestionService = Depends(service)):
    return svc.artifacts(job_id)
