"""Add the PostgreSQL-backed persistent document ingestion pipeline."""

import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "f2_persistent_ingestion"
down_revision = "e8_standards_library"
branch_labels = None
depends_on = None

jsonb = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "ingestion_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "document_version_id",
            sa.String(36),
            sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("extraction_config", jsonb, nullable=False, server_default="{}"),
        sa.Column("config_hash", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(255)),
        sa.Column("dedupe_key", sa.String(255)),
        sa.Column("force_reprocess", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer, nullable=False, server_default="3"),
        sa.Column(
            "available_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column("retry_at", sa.DateTime(timezone=True)),
        sa.Column("lease_owner", sa.String(255)),
        sa.Column("lease_token", sa.String(36)),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True)),
        sa.Column("cancel_requested", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("error_type", sa.String(255)),
        sa.Column("error_message", sa.Text),
        sa.Column(
            "requested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.UniqueConstraint("idempotency_key", name="uq_ingestion_jobs_idempotency_key"),
        sa.UniqueConstraint("dedupe_key", name="uq_ingestion_jobs_dedupe_key"),
    )
    op.create_index("ix_ingestion_jobs_document_version_id", "ingestion_jobs", ["document_version_id"])
    op.create_index("ix_ingestion_jobs_status", "ingestion_jobs", ["status"])
    op.create_index("ix_ingestion_jobs_available_at", "ingestion_jobs", ["available_at"])
    op.create_index("ix_ingestion_jobs_lease_expires_at", "ingestion_jobs", ["lease_expires_at"])

    op.create_table(
        "ingestion_attempts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("ingestion_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("attempt_number", sa.Integer, nullable=False),
        sa.Column("worker_id", sa.String(255), nullable=False),
        sa.Column("lease_token", sa.String(36), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="running"),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("error_type", sa.String(255)),
        sa.Column("error_message", sa.Text),
        sa.UniqueConstraint("job_id", "attempt_number", name="uq_ingestion_attempt_number"),
    )
    op.create_index("ix_ingestion_attempts_job_id", "ingestion_attempts", ["job_id"])

    op.create_table(
        "extraction_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("ingestion_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "attempt_id", sa.String(36), sa.ForeignKey("ingestion_attempts.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "document_version_id",
            sa.String(36),
            sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("engine", sa.String(100), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("engine_version", sa.String(100)),
        sa.Column("model_versions", jsonb, nullable=False, server_default="{}"),
        sa.Column("extraction_config", jsonb, nullable=False, server_default="{}"),
        sa.Column("warnings", jsonb, nullable=False, server_default="[]"),
        sa.Column("error_message", sa.Text),
        sa.Column("result_sha256", sa.String(64)),
        sa.Column("artifact_published", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("job_id", "attempt_id", name="uq_extraction_run_attempt"),
    )
    op.create_index("ix_extraction_runs_job_id", "extraction_runs", ["job_id"])
    op.create_index("ix_extraction_runs_attempt_id", "extraction_runs", ["attempt_id"])
    op.create_index("ix_extraction_runs_document_version_id", "extraction_runs", ["document_version_id"])

    bind = op.get_bind()
    existing_tables = set(inspect(bind).get_table_names())
    if "document_fragments" not in existing_tables:
        op.create_table(
            "document_fragments",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column(
                "extraction_run_id",
                sa.String(36),
                sa.ForeignKey("extraction_runs.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "document_version_id",
                sa.String(36),
                sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("ordinal", sa.Integer, nullable=False),
            sa.Column("content", sa.Text, nullable=False),
            sa.Column("source_metadata", jsonb, nullable=False, server_default="{}"),
            sa.Column("fragment_index", sa.Integer, nullable=False),
            sa.Column("fragment_type", sa.String(64), nullable=False),
            sa.Column("text", sa.Text),
            sa.Column("page_number", sa.Integer),
            sa.Column("bounding_box", jsonb),
            sa.Column("payload", jsonb, nullable=False, server_default="{}"),
            sa.Column("provenance", jsonb, nullable=False, server_default="{}"),
            sa.Column("content_hash", sa.String(64), nullable=False),
            sa.Column(
                "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
            ),
            sa.UniqueConstraint("document_version_id", "ordinal", name="uq_fragment_version_ordinal"),
            sa.UniqueConstraint("extraction_run_id", "fragment_index", name="uq_fragment_run_index"),
        )
    else:
        existing_columns = {column["name"] for column in inspect(bind).get_columns("document_fragments")}
        additions = {
            "extraction_run_id": sa.Column("extraction_run_id", sa.String(36), nullable=True),
            "ordinal": sa.Column("ordinal", sa.Integer, nullable=True),
            "content": sa.Column("content", sa.Text, nullable=True),
            "source_metadata": sa.Column("source_metadata", jsonb, nullable=True),
            "fragment_index": sa.Column("fragment_index", sa.Integer, nullable=True),
            "fragment_type": sa.Column("fragment_type", sa.String(64), nullable=True),
            "text": sa.Column("text", sa.Text, nullable=True),
            "bounding_box": sa.Column("bounding_box", jsonb, nullable=True),
            "payload": sa.Column("payload", jsonb, nullable=True),
            "provenance": sa.Column("provenance", jsonb, nullable=True),
            "content_hash": sa.Column("content_hash", sa.String(64), nullable=True),
            "created_at": sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        }
        for name, column in additions.items():
            if name not in existing_columns:
                op.add_column("document_fragments", column)
        foreign_keys = {fk.get("name") for fk in inspect(bind).get_foreign_keys("document_fragments")}
        if "document_fragments_extraction_run_id_fkey" not in foreign_keys:
            op.create_foreign_key(
                "document_fragments_extraction_run_id_fkey",
                "document_fragments",
                "extraction_runs",
                ["extraction_run_id"],
                ["id"],
                ondelete="CASCADE",
            )
        uniques = {item.get("name") for item in inspect(bind).get_unique_constraints("document_fragments")}
        if "uq_fragment_run_index" not in uniques:
            op.create_unique_constraint(
                "uq_fragment_run_index", "document_fragments", ["extraction_run_id", "fragment_index"]
            )
    op.create_index("ix_document_fragments_extraction_run_id", "document_fragments", ["extraction_run_id"])
    op.create_index("ix_document_fragments_document_version_id", "document_fragments", ["document_version_id"])
    op.create_index("ix_document_fragments_content_hash", "document_fragments", ["content_hash"])

    op.create_table(
        "extraction_artifacts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "extraction_run_id", sa.String(36), sa.ForeignKey("extraction_runs.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "document_version_id",
            sa.String(36),
            sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("artifact_type", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.String(1024), nullable=False, unique=True),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("size_bytes", sa.Integer, nullable=False),
        sa.Column("content_type", sa.String(128)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.UniqueConstraint("extraction_run_id", "artifact_type", name="uq_extraction_artifact_type"),
    )
    op.create_index("ix_extraction_artifacts_extraction_run_id", "extraction_artifacts", ["extraction_run_id"])
    op.create_index("ix_extraction_artifacts_document_version_id", "extraction_artifacts", ["document_version_id"])


def downgrade() -> None:
    op.drop_index("ix_extraction_artifacts_document_version_id", table_name="extraction_artifacts")
    op.drop_index("ix_extraction_artifacts_extraction_run_id", table_name="extraction_artifacts")
    op.drop_table("extraction_artifacts")
    bind = op.get_bind()
    fragment_columns = {column["name"] for column in inspect(bind).get_columns("document_fragments")}
    original_table = "ordinal" in fragment_columns and "content" in fragment_columns
    if original_table:
        for index_name in (
            "ix_document_fragments_content_hash",
            "ix_document_fragments_document_version_id",
            "ix_document_fragments_extraction_run_id",
        ):
            if index_name in {item["name"] for item in inspect(bind).get_indexes("document_fragments")}:
                op.drop_index(index_name, table_name="document_fragments")
        uniques = {item.get("name") for item in inspect(bind).get_unique_constraints("document_fragments")}
        if "uq_fragment_run_index" in uniques:
            op.drop_constraint("uq_fragment_run_index", "document_fragments", type_="unique")
        foreign_keys = {fk.get("name") for fk in inspect(bind).get_foreign_keys("document_fragments")}
        if "document_fragments_extraction_run_id_fkey" in foreign_keys:
            op.drop_constraint("document_fragments_extraction_run_id_fkey", "document_fragments", type_="foreignkey")
    else:
        op.drop_index("ix_document_fragments_content_hash", table_name="document_fragments")
        op.drop_index("ix_document_fragments_document_version_id", table_name="document_fragments")
        op.drop_index("ix_document_fragments_extraction_run_id", table_name="document_fragments")
        op.drop_table("document_fragments")
    op.drop_index("ix_extraction_runs_document_version_id", table_name="extraction_runs")
    op.drop_index("ix_extraction_runs_attempt_id", table_name="extraction_runs")
    op.drop_index("ix_extraction_runs_job_id", table_name="extraction_runs")
    op.drop_table("extraction_runs")
    op.drop_index("ix_ingestion_attempts_job_id", table_name="ingestion_attempts")
    op.drop_table("ingestion_attempts")
    op.drop_index("ix_ingestion_jobs_lease_expires_at", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_available_at", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_status", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_document_version_id", table_name="ingestion_jobs")
    op.drop_table("ingestion_jobs")
