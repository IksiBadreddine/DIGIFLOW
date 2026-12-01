"""Persist human review and publication of extracted knowledge."""

import sqlalchemy as sa

from alembic import op

revision = "g3_knowledge_review"
down_revision = "f2_persistent_ingestion"
branch_labels = None
depends_on = None


def _id():
    return sa.String(length=36)


def upgrade() -> None:
    op.create_table(
        "knowledge_extraction_runs",
        sa.Column("id", _id(), primary_key=True),
        sa.Column("document_id", _id(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "document_version_id", _id(), sa.ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("source_extraction_run_id", _id(), sa.ForeignKey("extraction_runs.id", ondelete="SET NULL")),
        sa.Column("status", sa.String(32), nullable=False, server_default="completed"),
        sa.Column("engine", sa.String(100), nullable=False, server_default="deterministic-first"),
        sa.Column("engine_version", sa.String(100)),
        sa.Column("configuration", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("warnings", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("idempotency_key", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("idempotency_key", name="uq_knowledge_run_idempotency"),
    )
    op.create_index("ix_knowledge_extraction_runs_document_id", "knowledge_extraction_runs", ["document_id"])
    op.create_index(
        "ix_knowledge_extraction_runs_document_version_id", "knowledge_extraction_runs", ["document_version_id"]
    )
    op.create_index(
        "ix_knowledge_extraction_runs_source_extraction_run_id",
        "knowledge_extraction_runs",
        ["source_extraction_run_id"],
    )
    op.create_index("ix_knowledge_extraction_runs_status", "knowledge_extraction_runs", ["status"])

    op.create_table(
        "knowledge_candidates",
        sa.Column("id", _id(), primary_key=True),
        sa.Column("run_id", _id(), sa.ForeignKey("knowledge_extraction_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("document_id", _id(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "document_version_id", _id(), sa.ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("source_extraction_run_id", _id(), sa.ForeignKey("extraction_runs.id", ondelete="SET NULL")),
        sa.Column("source_fragment_id", _id(), sa.ForeignKey("document_fragments.id", ondelete="SET NULL")),
        sa.Column("entity_type", sa.String(32), nullable=False, server_default="product"),
        sa.Column("manufacturer_name", sa.String(500)),
        sa.Column("manufacturer_id", _id(), sa.ForeignKey("manufacturers.id", ondelete="SET NULL")),
        sa.Column("product_reference", sa.String(255)),
        sa.Column("product_name", sa.String(500)),
        sa.Column("variant", sa.String(255)),
        sa.Column("category_name", sa.String(255)),
        sa.Column("category_id", _id(), sa.ForeignKey("product_categories.id", ondelete="SET NULL")),
        sa.Column("attribute_original", sa.String(255), nullable=False),
        sa.Column("attribute_normalized", sa.String(255)),
        sa.Column("value_original", sa.JSON()),
        sa.Column("value_normalized", sa.JSON()),
        sa.Column("value_type", sa.String(32)),
        sa.Column("unit_original", sa.String(64)),
        sa.Column("unit_normalized", sa.String(64)),
        sa.Column("page", sa.Integer()),
        sa.Column("table_row", sa.Integer()),
        sa.Column("table_column", sa.Integer()),
        sa.Column("evidence_quote", sa.Text()),
        sa.Column("evidence_location", sa.JSON()),
        sa.Column("method", sa.String(64), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("has_conflict", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending_review"),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("correction_reason", sa.Text()),
        sa.Column("rejection_reason", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("run_id", "fingerprint", name="uq_knowledge_candidate_fingerprint"),
    )
    for name, column in (
        ("run_id", "run_id"),
        ("document_id", "document_id"),
        ("document_version_id", "document_version_id"),
        ("source_extraction_run_id", "source_extraction_run_id"),
        ("source_fragment_id", "source_fragment_id"),
        ("manufacturer_id", "manufacturer_id"),
        ("category_id", "category_id"),
        ("status", "status"),
        ("attribute_normalized", "attribute_normalized"),
    ):
        op.create_index(f"ix_knowledge_candidates_{name}", "knowledge_candidates", [column])

    op.create_table(
        "knowledge_candidate_revisions",
        sa.Column("id", _id(), primary_key=True),
        sa.Column("candidate_id", _id(), sa.ForeignKey("knowledge_candidates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("changed_by", sa.String(255)),
        sa.Column("reason", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("candidate_id", "revision", name="uq_knowledge_revision"),
    )
    op.create_index("ix_knowledge_candidate_revisions_candidate_id", "knowledge_candidate_revisions", ["candidate_id"])

    op.create_table(
        "knowledge_candidate_evidence",
        sa.Column("id", _id(), primary_key=True),
        sa.Column("candidate_id", _id(), sa.ForeignKey("knowledge_candidates.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "document_version_id", _id(), sa.ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("fragment_id", _id(), sa.ForeignKey("document_fragments.id", ondelete="SET NULL"), nullable=False),
        sa.Column("page", sa.Integer()),
        sa.Column("location_key", sa.String(255), nullable=False, server_default=""),
        sa.Column("location", sa.JSON()),
        sa.Column("excerpt", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("candidate_id", "fragment_id", "page", "location_key", name="uq_knowledge_evidence"),
    )
    op.create_index("ix_knowledge_candidate_evidence_candidate_id", "knowledge_candidate_evidence", ["candidate_id"])

    op.create_table(
        "knowledge_decisions",
        sa.Column("id", _id(), primary_key=True),
        sa.Column("candidate_id", _id(), sa.ForeignKey("knowledge_candidates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=False),
        sa.Column("to_status", sa.String(32), nullable=False),
        sa.Column("decision", sa.String(64), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("decided_by", sa.String(255)),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(255), unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_knowledge_decisions_candidate_id", "knowledge_decisions", ["candidate_id"])

    op.create_table(
        "knowledge_publications",
        sa.Column("id", _id(), primary_key=True),
        sa.Column("candidate_id", _id(), sa.ForeignKey("knowledge_candidates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_type", sa.String(64), nullable=False),
        sa.Column("target_id", _id(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="published"),
        sa.Column("result", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("error_message", sa.Text()),
        sa.Column("idempotency_key", sa.String(255), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("candidate_id", "target_type", name="uq_knowledge_publication_target"),
    )
    op.create_index("ix_knowledge_publications_candidate_id", "knowledge_publications", ["candidate_id"])


def downgrade() -> None:
    op.drop_index("ix_knowledge_publications_candidate_id", table_name="knowledge_publications")
    op.drop_table("knowledge_publications")
    op.drop_index("ix_knowledge_decisions_candidate_id", table_name="knowledge_decisions")
    op.drop_table("knowledge_decisions")
    op.drop_index("ix_knowledge_candidate_evidence_candidate_id", table_name="knowledge_candidate_evidence")
    op.drop_table("knowledge_candidate_evidence")
    op.drop_index("ix_knowledge_candidate_revisions_candidate_id", table_name="knowledge_candidate_revisions")
    op.drop_table("knowledge_candidate_revisions")
    for name in (
        "attribute_normalized",
        "status",
        "category_id",
        "manufacturer_id",
        "source_fragment_id",
        "source_extraction_run_id",
        "document_version_id",
        "document_id",
        "run_id",
    ):
        op.drop_index(f"ix_knowledge_candidates_{name}", table_name="knowledge_candidates")
    op.drop_table("knowledge_candidates")
    for name in ("status", "source_extraction_run_id", "document_version_id", "document_id"):
        op.drop_index(f"ix_knowledge_extraction_runs_{name}", table_name="knowledge_extraction_runs")
    op.drop_table("knowledge_extraction_runs")
