"""Protect required review evidence and align the candidate lookup index."""

from alembic import op

revision = "g5_knowledge_evidence_integrity"
down_revision = "g4_knowledge_standard_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_knowledge_candidates_product_reference", "knowledge_candidates", ["product_reference"])
    # A required evidence fragment cannot use SET NULL. Preserve the cited source.
    op.drop_constraint(
        "knowledge_candidate_evidence_fragment_id_fkey", "knowledge_candidate_evidence", type_="foreignkey"
    )
    op.create_foreign_key(
        "knowledge_candidate_evidence_fragment_id_fkey",
        "knowledge_candidate_evidence",
        "document_fragments",
        ["fragment_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        "knowledge_candidate_evidence_fragment_id_fkey", "knowledge_candidate_evidence", type_="foreignkey"
    )
    op.create_foreign_key(
        "knowledge_candidate_evidence_fragment_id_fkey",
        "knowledge_candidate_evidence",
        "document_fragments",
        ["fragment_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.drop_index("ix_knowledge_candidates_product_reference", table_name="knowledge_candidates")
