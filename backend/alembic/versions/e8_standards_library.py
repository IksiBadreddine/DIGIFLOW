"""Add the additive Standards Library schema for S2-T04."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "e8_standards_library"
down_revision = "d7_product_catalogue"
branch_labels = None
depends_on = None

jsonb = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "standards",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("reference", sa.String(255), nullable=False),
        sa.Column("normalized_reference", sa.String(255), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("organization", sa.String(255), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("domains", jsonb, nullable=False, server_default="[]"),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("normalized_reference", name="uq_standard_normalized_reference"),
    )
    op.create_index("ix_standards_normalized_reference", "standards", ["normalized_reference"])
    op.create_index("ix_standards_status", "standards", ["status"])

    op.create_table(
        "standard_editions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("standard_id", sa.String(36), sa.ForeignKey("standards.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reference", sa.String(255), nullable=False),
        sa.Column("normalized_reference", sa.String(255), nullable=False),
        sa.Column("publication_date", sa.Date),
        sa.Column("status", sa.String(32), nullable=False, server_default="unknown"),
        sa.Column("replaced_edition_id", sa.String(36), sa.ForeignKey("standard_editions.id", ondelete="SET NULL")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.UniqueConstraint("standard_id", "normalized_reference", name="uq_standard_edition_reference"),
    )
    op.create_index("ix_standard_editions_standard_id", "standard_editions", ["standard_id"])
    op.create_index("ix_standard_editions_status", "standard_editions", ["status"])

    op.create_table(
        "standard_clauses",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "edition_id", sa.String(36), sa.ForeignKey("standard_editions.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("parent_clause_id", sa.String(36), sa.ForeignKey("standard_clauses.id", ondelete="CASCADE")),
        sa.Column("number", sa.String(100), nullable=False),
        sa.Column("normalized_number", sa.String(100), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("content", sa.Text),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.UniqueConstraint("edition_id", "normalized_number", name="uq_standard_clause_number"),
    )
    op.create_index("ix_standard_clauses_edition_id", "standard_clauses", ["edition_id"])
    op.create_index("ix_standard_clauses_parent_clause_id", "standard_clauses", ["parent_clause_id"])

    op.create_table(
        "standard_documents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "edition_id", sa.String(36), sa.ForeignKey("standard_editions.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "document_version_id",
            sa.String(36),
            sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(64), nullable=False, server_default="source"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.UniqueConstraint("edition_id", "document_version_id", name="uq_standard_document_version"),
    )
    op.create_index("ix_standard_documents_edition_id", "standard_documents", ["edition_id"])

    op.create_table(
        "clause_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("clause_id", sa.String(36), sa.ForeignKey("standard_clauses.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "document_version_id",
            sa.String(36),
            sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_number", sa.Integer),
        sa.Column("location", sa.String(500)),
        sa.Column("excerpt", sa.Text),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
    )
    op.create_index("ix_clause_evidence_clause_id", "clause_evidence", ["clause_id"])

    op.create_table(
        "clause_references",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "source_clause_id", sa.String(36), sa.ForeignKey("standard_clauses.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("target_clause_id", sa.String(36), sa.ForeignKey("standard_clauses.id", ondelete="SET NULL")),
        sa.Column("target_standard_id", sa.String(36), sa.ForeignKey("standards.id", ondelete="SET NULL")),
        sa.Column("external_reference", sa.String(500)),
        sa.Column("relation_type", sa.String(64), nullable=False, server_default="references"),
        sa.Column("note", sa.Text),
        sa.Column("resolved", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.UniqueConstraint(
            "source_clause_id",
            "target_clause_id",
            "target_standard_id",
            "external_reference",
            name="uq_clause_reference_target",
        ),
    )
    op.create_index("ix_clause_references_source_clause_id", "clause_references", ["source_clause_id"])


def downgrade() -> None:
    op.drop_index("ix_clause_references_source_clause_id", table_name="clause_references")
    op.drop_table("clause_references")
    op.drop_index("ix_clause_evidence_clause_id", table_name="clause_evidence")
    op.drop_table("clause_evidence")
    op.drop_index("ix_standard_documents_edition_id", table_name="standard_documents")
    op.drop_table("standard_documents")
    op.drop_index("ix_standard_clauses_parent_clause_id", table_name="standard_clauses")
    op.drop_index("ix_standard_clauses_edition_id", table_name="standard_clauses")
    op.drop_table("standard_clauses")
    op.drop_index("ix_standard_editions_status", table_name="standard_editions")
    op.drop_index("ix_standard_editions_standard_id", table_name="standard_editions")
    op.drop_table("standard_editions")
    op.drop_index("ix_standards_status", table_name="standards")
    op.drop_index("ix_standards_normalized_reference", table_name="standards")
    op.drop_table("standards")
