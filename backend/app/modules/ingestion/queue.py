from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Protocol
from uuid import uuid4

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from config import Settings, get_settings

from .models import IngestionAttempt, IngestionJob


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class QueueClaim:
    job_id: str
    attempt_id: str
    document_version_id: str
    extraction_config: dict
    worker_id: str
    lease_token: str
    attempt_number: int
    max_attempts: int


class JobQueue(Protocol):
    def claim(self, worker_id: str) -> QueueClaim | None: ...


class PostgresJobQueue:
    """Small queue abstraction backed by PostgreSQL row locking."""

    def __init__(self, session_factory, settings: Settings | None = None):
        self.session_factory = session_factory
        self.settings = settings or get_settings()

    def claim(self, worker_id: str) -> QueueClaim | None:
        now = now_utc()
        session: Session = self.session_factory()
        try:
            eligible = or_(
                and_(
                    IngestionJob.status.in_(["queued", "retry_scheduled"]),
                    IngestionJob.available_at <= now,
                ),
                and_(IngestionJob.status == "running", IngestionJob.lease_expires_at < now),
            )
            job = session.scalar(
                select(IngestionJob)
                .where(eligible, IngestionJob.cancel_requested.is_(False))
                .order_by(IngestionJob.available_at, IngestionJob.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if job is None:
                session.rollback()
                return None
            lease_token = str(uuid4())
            job.status = "running"
            job.lease_owner = worker_id
            job.lease_token = lease_token
            job.lease_expires_at = now + timedelta(seconds=self.settings.ingestion_lease_seconds)
            job.heartbeat_at = now
            job.started_at = job.started_at or now
            job.attempts += 1
            attempt = IngestionAttempt(
                job_id=job.id,
                attempt_number=job.attempts,
                worker_id=worker_id,
                lease_token=lease_token,
                status="running",
                heartbeat_at=now,
            )
            session.add(attempt)
            session.commit()
            return QueueClaim(
                job_id=job.id,
                attempt_id=attempt.id,
                document_version_id=job.document_version_id,
                extraction_config=dict(job.extraction_config or {}),
                worker_id=worker_id,
                lease_token=lease_token,
                attempt_number=job.attempts,
                max_attempts=job.max_attempts,
            )
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def heartbeat(self, claim: QueueClaim) -> bool:
        now = now_utc()
        session: Session = self.session_factory()
        try:
            job = session.scalar(
                select(IngestionJob).where(
                    IngestionJob.id == claim.job_id,
                    IngestionJob.status == "running",
                    IngestionJob.lease_owner == claim.worker_id,
                    IngestionJob.lease_token == claim.lease_token,
                    IngestionJob.lease_expires_at >= now,
                )
            )
            if job is None:
                session.rollback()
                return False
            expiry = now + timedelta(seconds=self.settings.ingestion_lease_seconds)
            job.heartbeat_at = now
            job.lease_expires_at = expiry
            attempt = session.scalar(
                select(IngestionAttempt).where(
                    IngestionAttempt.id == claim.attempt_id,
                    IngestionAttempt.lease_token == claim.lease_token,
                )
            )
            if attempt:
                attempt.heartbeat_at = now
            session.commit()
            return True
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def cancel(self, job_id: str) -> IngestionJob | None:
        session: Session = self.session_factory()
        try:
            job = session.scalar(select(IngestionJob).where(IngestionJob.id == job_id).with_for_update())
            if job is None:
                session.rollback()
                return None
            job.cancel_requested = True
            if job.status in {"queued", "retry_scheduled"}:
                job.status = "cancelled"
                job.completed_at = now_utc()
                job.dedupe_key = None
            session.commit()
            session.refresh(job)
            return job
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
