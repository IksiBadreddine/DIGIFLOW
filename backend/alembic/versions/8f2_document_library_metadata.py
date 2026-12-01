"""Add document-library metadata to version rows."""
from alembic import op
import sqlalchemy as sa

revision = "8f2_document_library_metadata"
down_revision = "d2d031f9b8ef"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("document_versions", sa.Column("storage_key", sa.String(1024), nullable=False, server_default=""))
    op.add_column("document_versions", sa.Column("title", sa.String(500)))
    op.add_column("document_versions", sa.Column("description", sa.Text))
    op.add_column("document_versions", sa.Column("category", sa.String(64), nullable=False, server_default="OTHER"))
    op.add_column("document_versions", sa.Column("domains", sa.JSON, nullable=False, server_default="[]"))
    op.add_column("document_versions", sa.Column("language", sa.String(16)))
    op.add_column("document_versions", sa.Column("archived_at", sa.DateTime(timezone=True)))

def downgrade() -> None:
    for name in ("archived_at", "language", "domains", "category", "description", "title", "storage_key"):
        op.drop_column("document_versions", name)
