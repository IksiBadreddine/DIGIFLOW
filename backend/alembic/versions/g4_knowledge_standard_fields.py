"""Add normative fields to knowledge candidates."""

import sqlalchemy as sa

from alembic import op

revision = "g4_knowledge_standard_fields"
down_revision = "g3_knowledge_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("knowledge_candidates", sa.Column("standard_reference", sa.String(255), nullable=True))
    op.add_column("knowledge_candidates", sa.Column("standard_title", sa.String(500), nullable=True))
    op.add_column("knowledge_candidates", sa.Column("standard_organization", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("knowledge_candidates", "standard_organization")
    op.drop_column("knowledge_candidates", "standard_title")
    op.drop_column("knowledge_candidates", "standard_reference")
