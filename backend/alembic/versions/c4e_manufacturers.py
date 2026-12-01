"""Extend the reference manufacturer table for S2-T02.

The migration is additive: the existing ``manufacturers`` table is retained and
extended, aliases get their own normalized unique table, and documents gain an
optional manufacturer reference.
"""

from alembic import op
import sqlalchemy as sa


revision = "c4e_manufacturers"
down_revision = "8f2_document_library_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("manufacturers", sa.Column("normalized_name", sa.String(255), nullable=True))
    op.add_column("manufacturers", sa.Column("description", sa.Text()))
    op.add_column("manufacturers", sa.Column("website_url", sa.String(2048)))
    op.add_column("manufacturers", sa.Column("country", sa.String(100)))
    op.add_column("manufacturers", sa.Column("domains", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("manufacturers", sa.Column("status", sa.String(32), nullable=False, server_default="active"))
    op.add_column(
        "manufacturers",
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.add_column(
        "manufacturers",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.add_column("manufacturers", sa.Column("archived_at", sa.DateTime(timezone=True)))
    op.execute(
        sa.text(
            "UPDATE manufacturers SET normalized_name = lower(regexp_replace(trim(name), '\\s+', ' ', 'g')) "
            "WHERE normalized_name IS NULL"
        )
    )
    op.alter_column("manufacturers", "normalized_name", nullable=False)
    op.create_unique_constraint("uq_manufacturers_normalized_name", "manufacturers", ["normalized_name"])
    op.create_index("ix_manufacturers_status", "manufacturers", ["status"])

    op.create_table(
        "manufacturer_aliases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "manufacturer_id",
            sa.String(36),
            sa.ForeignKey("manufacturers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("alias", sa.String(255), nullable=False),
        sa.Column("normalized_alias", sa.String(255), nullable=False),
        sa.UniqueConstraint("normalized_alias", name="uq_manufacturer_alias_normalized"),
    )
    op.create_index("ix_manufacturer_aliases_manufacturer_id", "manufacturer_aliases", ["manufacturer_id"])
    op.create_index("ix_manufacturer_aliases_normalized_alias", "manufacturer_aliases", ["normalized_alias"])

    op.add_column("documents", sa.Column("manufacturer_id", sa.String(36), nullable=True))
    op.create_foreign_key(
        "fk_documents_manufacturer_id",
        "documents",
        "manufacturers",
        ["manufacturer_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_documents_manufacturer_id", "documents", ["manufacturer_id"])


def downgrade() -> None:
    op.drop_index("ix_documents_manufacturer_id", table_name="documents")
    op.drop_constraint("fk_documents_manufacturer_id", "documents", type_="foreignkey")
    op.drop_column("documents", "manufacturer_id")
    op.drop_index("ix_manufacturer_aliases_normalized_alias", table_name="manufacturer_aliases")
    op.drop_index("ix_manufacturer_aliases_manufacturer_id", table_name="manufacturer_aliases")
    op.drop_table("manufacturer_aliases")
    op.drop_index("ix_manufacturers_status", table_name="manufacturers")
    op.drop_constraint("uq_manufacturers_normalized_name", "manufacturers", type_="unique")
    for column in (
        "archived_at",
        "updated_at",
        "created_at",
        "status",
        "domains",
        "country",
        "website_url",
        "description",
        "normalized_name",
    ):
        op.drop_column("manufacturers", column)
