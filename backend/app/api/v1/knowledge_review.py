# ruff: noqa: B008
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.knowledge_review.schemas import (
    BulkDecisionRequest,
    CandidateCorrection,
    CandidateList,
    CandidateOut,
    DecisionRequest,
    ExtractionRunCreate,
    ExtractionRunOut,
    ExtractionTrigger,
    HistoryOut,
    PublicationOut,
    ReviewStatus,
)
from app.modules.knowledge_review.service import KnowledgeReviewService

router = APIRouter(tags=["knowledge-review"])


def service(db: Session = Depends(get_db)) -> KnowledgeReviewService:
    return KnowledgeReviewService(db)


@router.post("/knowledge-extraction/runs", response_model=ExtractionRunOut, status_code=201)
def create_extraction_run(data: ExtractionRunCreate, svc: KnowledgeReviewService = Depends(service)):
    return svc.create_run(
        data.model_dump(),
        idempotency_key=data.idempotency_key,
        source_extraction_run_id=data.source_extraction_run_id,
        engine=data.engine,
        engine_version=data.engine_version,
        configuration=data.configuration,
    )


@router.get("/knowledge-extraction/runs/{run_id}", response_model=ExtractionRunOut)
def get_extraction_run(run_id: str, svc: KnowledgeReviewService = Depends(service)):
    return svc.get_run(run_id)


@router.post("/knowledge-extraction/runs/trigger", response_model=ExtractionRunOut, status_code=201)
def trigger_extraction(data: ExtractionTrigger, svc: KnowledgeReviewService = Depends(service)):
    return svc.trigger_from_ingestion(
        data.document_version_id,
        data.source_extraction_run_id,
        idempotency_key=data.idempotency_key,
        engine=data.engine,
        engine_version=data.engine_version,
        configuration=data.configuration,
    )


@router.get("/knowledge-candidates", response_model=CandidateList)
def list_candidates(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: ReviewStatus | None = None,
    document_version_id: str | None = None,
    run_id: str | None = None,
    search: str | None = None,
    svc: KnowledgeReviewService = Depends(service),
):
    return svc.list_candidates(
        limit,
        offset,
        status=status.value if status else None,
        document_version_id=document_version_id,
        run_id=run_id,
        search=search,
    )


@router.get("/knowledge-candidates/{candidate_id}", response_model=CandidateOut)
def get_candidate(candidate_id: str, svc: KnowledgeReviewService = Depends(service)):
    return svc.get_candidate(candidate_id)


@router.patch("/knowledge-candidates/{candidate_id}", response_model=CandidateOut)
def correct_candidate(candidate_id: str, data: CandidateCorrection, svc: KnowledgeReviewService = Depends(service)):
    return svc.correct(
        candidate_id,
        data.values,
        expected_revision=data.expected_revision,
        reason=data.reason,
        changed_by=data.changed_by,
    )


@router.post("/knowledge-candidates/{candidate_id}/approve", response_model=CandidateOut)
def approve_candidate(
    candidate_id: str, data: DecisionRequest | None = None, svc: KnowledgeReviewService = Depends(service)
):
    payload = data or DecisionRequest()
    return svc.decide(
        candidate_id,
        ReviewStatus.APPROVED.value,
        reason=payload.reason,
        decided_by=payload.decided_by,
        expected_revision=payload.expected_revision,
        idempotency_key=payload.idempotency_key,
    )


@router.post("/knowledge-candidates/{candidate_id}/reject", response_model=CandidateOut)
def reject_candidate(candidate_id: str, data: DecisionRequest, svc: KnowledgeReviewService = Depends(service)):
    return svc.decide(
        candidate_id,
        ReviewStatus.REJECTED.value,
        reason=data.reason,
        decided_by=data.decided_by,
        expected_revision=data.expected_revision,
        idempotency_key=data.idempotency_key,
    )


@router.post("/knowledge-candidates/{candidate_id}/needs-correction", response_model=CandidateOut)
def request_correction(candidate_id: str, data: DecisionRequest, svc: KnowledgeReviewService = Depends(service)):
    return svc.decide(
        candidate_id,
        ReviewStatus.NEEDS_CORRECTION.value,
        reason=data.reason,
        decided_by=data.decided_by,
        expected_revision=data.expected_revision,
        idempotency_key=data.idempotency_key,
    )


@router.post("/knowledge-candidates/{candidate_id}/resolve-conflict", response_model=CandidateOut)
def resolve_conflict(candidate_id: str, data: CandidateCorrection, svc: KnowledgeReviewService = Depends(service)):
    svc.correct(
        candidate_id,
        data.values,
        expected_revision=data.expected_revision,
        reason=data.reason,
        changed_by=data.changed_by,
    )
    return svc.decide(
        candidate_id, ReviewStatus.PENDING_REVIEW.value, reason="conflict resolved", decided_by=data.changed_by
    )


@router.post("/knowledge-candidates/bulk/approve", response_model=list[CandidateOut])
def bulk_approve(data: BulkDecisionRequest, svc: KnowledgeReviewService = Depends(service)):
    return svc.bulk_decide(
        data.candidate_ids, ReviewStatus.APPROVED.value, reason=data.reason, decided_by=data.decided_by
    )


@router.post("/knowledge-candidates/bulk/reject", response_model=list[CandidateOut])
def bulk_reject(data: BulkDecisionRequest, svc: KnowledgeReviewService = Depends(service)):
    return svc.bulk_decide(
        data.candidate_ids, ReviewStatus.REJECTED.value, reason=data.reason, decided_by=data.decided_by
    )


@router.post("/knowledge-candidates/bulk/publish", response_model=list[PublicationOut])
def bulk_publish(data: BulkDecisionRequest, svc: KnowledgeReviewService = Depends(service)):
    return svc.bulk_publish(data.candidate_ids)


@router.post("/knowledge-candidates/{candidate_id}/publish", response_model=PublicationOut)
def publish_candidate(
    candidate_id: str,
    request: Request,
    data: DecisionRequest | None = None,
    svc: KnowledgeReviewService = Depends(service),
):
    return svc.publish(candidate_id, idempotency_key=(data.idempotency_key if data else None))


@router.get("/knowledge-candidates/{candidate_id}/history", response_model=HistoryOut)
def candidate_history(candidate_id: str, svc: KnowledgeReviewService = Depends(service)):
    return svc.history(candidate_id)
