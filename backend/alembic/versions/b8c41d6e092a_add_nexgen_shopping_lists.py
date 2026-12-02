"""Immutable schema for member-owned internal nutrition shopping lists.

Revision ID: b8c41d6e092a
Revises: f3a910b82c44
"""

from alembic import op
import sqlalchemy as sa

revision = "b8c41d6e092a"
down_revision = "f3a910b82c44"
branch_labels = None
depends_on = None


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("nexgen_products"):
        op.create_table(
            "nexgen_products",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column("sku", sa.String(length=100), nullable=False, primary_key=False),
            sa.Column("name", sa.String(length=180), nullable=False, primary_key=False),
            sa.Column(
                "flavor", sa.String(length=100), nullable=False, primary_key=False
            ),
            sa.Column(
                "family", sa.String(length=100), nullable=False, primary_key=False
            ),
            sa.Column("ingredients", sa.Text(), nullable=False, primary_key=False),
            sa.Column("allergens", sa.Text(), nullable=False, primary_key=False),
            sa.Column("programs", sa.Text(), nullable=False, primary_key=False),
            sa.Column("dietary_tags", sa.Text(), nullable=False, primary_key=False),
            sa.Column(
                "servings_per_container",
                sa.String(length=30),
                nullable=False,
                primary_key=False,
            ),
            sa.Column(
                "plan_daily_servings",
                sa.String(length=30),
                nullable=False,
                primary_key=False,
            ),
            sa.Column(
                "max_daily_servings",
                sa.String(length=30),
                nullable=False,
                primary_key=False,
            ),
            sa.Column("price_cents", sa.Integer(), nullable=True, primary_key=False),
            sa.Column(
                "currency", sa.String(length=3), nullable=False, primary_key=False
            ),
            sa.Column(
                "source_url", sa.String(length=700), nullable=False, primary_key=False
            ),
            sa.Column(
                "product_url", sa.String(length=700), nullable=False, primary_key=False
            ),
            sa.Column("reviewed_by", sa.Integer(), nullable=False, primary_key=False),
            sa.Column(
                "professional_review_evidence",
                sa.String(length=600),
                nullable=False,
                primary_key=False,
            ),
            sa.Column("verified_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.Column("active", sa.Boolean(), nullable=False, primary_key=False),
            sa.UniqueConstraint("sku"),
            sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"]),
        )
    if not sa.inspect(op.get_bind()).has_table("nexgen_shopping_lists"):
        op.create_table(
            "nexgen_shopping_lists",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column("member_id", sa.Integer(), nullable=False, primary_key=False),
            sa.Column("supply_days", sa.Integer(), nullable=False, primary_key=False),
            sa.Column(
                "program", sa.String(length=80), nullable=False, primary_key=False
            ),
            sa.Column("snapshot", sa.Text(), nullable=False, primary_key=False),
            sa.Column(
                "status", sa.String(length=30), nullable=False, primary_key=False
            ),
            sa.Column(
                "reminder_opt_in", sa.Boolean(), nullable=False, primary_key=False
            ),
            sa.Column("reminder_at", sa.DateTime(), nullable=True, primary_key=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.Column("approved_at", sa.DateTime(), nullable=True, primary_key=False),
            sa.ForeignKeyConstraint(["member_id"], ["members.id"]),
        )
        op.create_index(
            "ix_nexgen_shopping_lists_member_id",
            "nexgen_shopping_lists",
            ["member_id"],
            unique=False,
        )
    if not sa.inspect(op.get_bind()).has_table("nexgen_activity"):
        op.create_table(
            "nexgen_activity",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column("member_id", sa.Integer(), nullable=False, primary_key=False),
            sa.Column(
                "list_id", sa.String(length=32), nullable=True, primary_key=False
            ),
            sa.Column("kind", sa.String(length=50), nullable=False, primary_key=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.ForeignKeyConstraint(["member_id"], ["members.id"]),
            sa.ForeignKeyConstraint(["list_id"], ["nexgen_shopping_lists.id"]),
        )
        op.create_index(
            "ix_nexgen_activity_member_id",
            "nexgen_activity",
            ["member_id"],
            unique=False,
        )
    if not sa.inspect(op.get_bind()).has_table("nexgen_ai_usage"):
        op.create_table(
            "nexgen_ai_usage",
            sa.Column("member_id", sa.Integer(), nullable=False, primary_key=True),
            sa.Column("month", sa.String(length=7), nullable=False, primary_key=True),
            sa.Column("count", sa.Integer(), nullable=False, primary_key=False),
            sa.ForeignKeyConstraint(["member_id"], ["members.id"]),
        )


def downgrade():
    # Only this module’s records are removed. Existing CRM tables are untouched.
    if sa.inspect(op.get_bind()).has_table("nexgen_ai_usage"):
        op.drop_table("nexgen_ai_usage")
    if sa.inspect(op.get_bind()).has_table("nexgen_activity"):
        op.drop_table("nexgen_activity")
    if sa.inspect(op.get_bind()).has_table("nexgen_shopping_lists"):
        op.drop_table("nexgen_shopping_lists")
    if sa.inspect(op.get_bind()).has_table("nexgen_products"):
        op.drop_table("nexgen_products")
