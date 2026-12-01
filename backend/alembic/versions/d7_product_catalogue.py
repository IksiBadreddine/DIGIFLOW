"""Add the relational product catalogue and evidence model for S2-T03."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "d7_product_catalogue"
down_revision = "c4e_manufacturers"
branch_labels = None
depends_on = None

jsonb = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "product_categories",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("code", sa.String(100), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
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
        sa.UniqueConstraint("code", name="uq_product_category_code"),
    )
    op.create_index("ix_product_categories_code", "product_categories", ["code"])
    op.create_index("ix_product_categories_status", "product_categories", ["status"])

    op.create_table(
        "attribute_definitions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "category_id", sa.String(36), sa.ForeignKey("product_categories.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("code", sa.String(100), nullable=False),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("value_type", sa.String(32), nullable=False),
        sa.Column("unit", sa.String(32)),
        sa.Column("allowed_values", jsonb, nullable=False, server_default="[]"),
        sa.Column("required", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.UniqueConstraint("category_id", "code", name="uq_attribute_category_code"),
    )
    op.create_index("ix_attribute_definitions_category_id", "attribute_definitions", ["category_id"])

    op.add_column("products", sa.Column("normalized_reference", sa.String(255), nullable=True))
    op.add_column("products", sa.Column("category_id", sa.String(36), nullable=True))
    op.add_column("products", sa.Column("description", sa.Text))
    op.add_column("products", sa.Column("status", sa.String(32), nullable=False, server_default="active"))
    op.add_column(
        "products",
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
    )
    op.add_column(
        "products",
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
    )
    op.add_column("products", sa.Column("archived_at", sa.DateTime(timezone=True)))
    op.add_column("products", sa.Column("extra_data", jsonb, nullable=False, server_default="{}"))
    op.execute(
        sa.text(
            "UPDATE products SET normalized_reference = lower(regexp_replace(trim(reference), '\\s+', ' ', 'g')) "
            "WHERE normalized_reference IS NULL"
        )
    )
    op.alter_column("products", "normalized_reference", nullable=False)
    op.create_foreign_key(
        "fk_products_category_id", "products", "product_categories", ["category_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index("ix_products_normalized_reference", "products", ["normalized_reference"])
    op.create_index("ix_products_status", "products", ["status"])
    op.create_unique_constraint(
        "uq_product_manufacturer_reference", "products", ["manufacturer_id", "normalized_reference"]
    )

    op.create_table(
        "product_specifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("product_id", sa.String(36), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "attribute_definition_id",
            sa.String(36),
            sa.ForeignKey("attribute_definitions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("value_json", jsonb),
        sa.Column("is_unknown", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("unit", sa.String(32)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.UniqueConstraint("product_id", "attribute_definition_id", name="uq_product_attribute_definition"),
    )
    op.create_index("ix_product_specifications_product_id", "product_specifications", ["product_id"])

    op.create_table(
        "product_documents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("product_id", sa.String(36), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "document_version_id",
            sa.String(36),
            sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(64), nullable=False, server_default="reference"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.UniqueConstraint("product_id", "document_version_id", name="uq_product_document_version"),
    )
    op.create_index("ix_product_documents_product_id", "product_documents", ["product_id"])

    op.create_table(
        "specification_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "specification_id",
            sa.String(36),
            sa.ForeignKey("product_specifications.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
    op.create_index("ix_specification_evidence_specification_id", "specification_evidence", ["specification_id"])


def downgrade() -> None:
    op.drop_index("ix_specification_evidence_specification_id", table_name="specification_evidence")
    op.drop_table("specification_evidence")
    op.drop_index("ix_product_documents_product_id", table_name="product_documents")
    op.drop_table("product_documents")
    op.drop_index("ix_product_specifications_product_id", table_name="product_specifications")
    op.drop_table("product_specifications")
    op.drop_constraint("uq_product_manufacturer_reference", "products", type_="unique")
    op.drop_index("ix_products_status", table_name="products")
    op.drop_index("ix_products_normalized_reference", table_name="products")
    op.drop_constraint("fk_products_category_id", "products", type_="foreignkey")
    for column in (
        "extra_data",
        "archived_at",
        "updated_at",
        "created_at",
        "status",
        "description",
        "category_id",
        "normalized_reference",
    ):
        op.drop_column("products", column)
    op.drop_index("ix_attribute_definitions_category_id", table_name="attribute_definitions")
    op.drop_table("attribute_definitions")
    op.drop_index("ix_product_categories_status", table_name="product_categories")
    op.drop_index("ix_product_categories_code", table_name="product_categories")
    op.drop_table("product_categories")
