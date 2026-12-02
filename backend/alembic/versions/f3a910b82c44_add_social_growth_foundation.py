"""Immutable schema for the isolated marketing foundation.

Revision ID: f3a910b82c44
Revises: e2f710c921ab
"""

from alembic import op
import sqlalchemy as sa

revision = "f3a910b82c44"
down_revision = "e2f710c921ab"
branch_labels = None
depends_on = None


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("growth_request_budgets"):
        op.create_table(
            "growth_request_budgets",
            sa.Column("scope", sa.String(length=20), nullable=False, primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False, primary_key=True),
            sa.Column("bucket", sa.String(length=12), nullable=False, primary_key=True),
            sa.Column("count", sa.Integer(), nullable=False, primary_key=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        )
    if not sa.inspect(op.get_bind()).has_table("growth_organizations"):
        op.create_table(
            "growth_organizations",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column("name", sa.String(length=160), nullable=False, primary_key=False),
            sa.Column("mode", sa.String(length=20), nullable=False, primary_key=False),
            sa.Column("paused", sa.Boolean(), nullable=False, primary_key=False),
            sa.Column("ai_limit", sa.Integer(), nullable=False, primary_key=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, primary_key=False),
        )
    if not sa.inspect(op.get_bind()).has_table("growth_memberships"):
        op.create_table(
            "growth_memberships",
            sa.Column("org_id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column("user_id", sa.Integer(), nullable=False, primary_key=True),
            sa.Column("role", sa.String(length=20), nullable=False, primary_key=False),
            sa.ForeignKeyConstraint(["org_id"], ["growth_organizations.id"]),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        )
    if not sa.inspect(op.get_bind()).has_table("growth_brands"):
        op.create_table(
            "growth_brands",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column(
                "org_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column("name", sa.String(length=160), nullable=False, primary_key=False),
            sa.Column("voice", sa.Text(), nullable=False, primary_key=False),
            sa.Column(
                "audience", sa.String(length=600), nullable=False, primary_key=False
            ),
            sa.Column(
                "market", sa.String(length=160), nullable=False, primary_key=False
            ),
            sa.Column(
                "website", sa.String(length=500), nullable=False, primary_key=False
            ),
            sa.Column("color", sa.String(length=7), nullable=False, primary_key=False),
            sa.UniqueConstraint("org_id", "name"),
            sa.ForeignKeyConstraint(["org_id"], ["growth_organizations.id"]),
            sa.UniqueConstraint("org_id", "id"),
        )
        op.create_index(
            "ix_growth_brands_org_id", "growth_brands", ["org_id"], unique=False
        )
    if not sa.inspect(op.get_bind()).has_table("growth_content"):
        op.create_table(
            "growth_content",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column(
                "org_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column(
                "brand_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column(
                "title", sa.String(length=200), nullable=False, primary_key=False
            ),
            sa.Column("body", sa.Text(), nullable=False, primary_key=False),
            sa.Column(
                "platform", sa.String(length=40), nullable=False, primary_key=False
            ),
            sa.Column(
                "audience", sa.String(length=600), nullable=False, primary_key=False
            ),
            sa.Column(
                "objective", sa.String(length=300), nullable=False, primary_key=False
            ),
            sa.Column(
                "keyword", sa.String(length=200), nullable=False, primary_key=False
            ),
            sa.Column("cta", sa.String(length=300), nullable=False, primary_key=False),
            sa.Column(
                "source", sa.String(length=30), nullable=False, primary_key=False
            ),
            sa.Column(
                "status", sa.String(length=30), nullable=False, primary_key=False
            ),
            sa.Column("version", sa.Integer(), nullable=False, primary_key=False),
            sa.Column("created_by", sa.Integer(), nullable=False, primary_key=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
            sa.ForeignKeyConstraint(["org_id"], ["growth_organizations.id"]),
            sa.UniqueConstraint("org_id", "id"),
            sa.ForeignKeyConstraint(
                ["org_id", "brand_id"], ["growth_brands.org_id", "growth_brands.id"]
            ),
        )
        op.create_index(
            "ix_growth_content_org_id", "growth_content", ["org_id"], unique=False
        )
    if not sa.inspect(op.get_bind()).has_table("growth_content_versions"):
        op.create_table(
            "growth_content_versions",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column(
                "org_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column(
                "content_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column("version", sa.Integer(), nullable=False, primary_key=False),
            sa.Column("snapshot", sa.Text(), nullable=False, primary_key=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.UniqueConstraint("content_id", "version"),
            sa.ForeignKeyConstraint(
                ["org_id", "content_id"], ["growth_content.org_id", "growth_content.id"]
            ),
        )
        op.create_index(
            "ix_growth_content_versions_org_id",
            "growth_content_versions",
            ["org_id"],
            unique=False,
        )
    if not sa.inspect(op.get_bind()).has_table("growth_approvals"):
        op.create_table(
            "growth_approvals",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column(
                "org_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column(
                "content_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column("version", sa.Integer(), nullable=False, primary_key=False),
            sa.Column("reviewer_id", sa.Integer(), nullable=False, primary_key=False),
            sa.Column(
                "decision", sa.String(length=20), nullable=False, primary_key=False
            ),
            sa.Column("created_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"]),
            sa.ForeignKeyConstraint(
                ["org_id", "content_id"], ["growth_content.org_id", "growth_content.id"]
            ),
        )
        op.create_index(
            "ix_growth_approvals_org_id", "growth_approvals", ["org_id"], unique=False
        )
    if not sa.inspect(op.get_bind()).has_table("growth_publishing_plans"):
        op.create_table(
            "growth_publishing_plans",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column(
                "org_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column(
                "content_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column("version", sa.Integer(), nullable=False, primary_key=False),
            sa.Column("scheduled_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.Column(
                "status", sa.String(length=20), nullable=False, primary_key=False
            ),
            sa.ForeignKeyConstraint(
                ["org_id", "content_id"], ["growth_content.org_id", "growth_content.id"]
            ),
        )
        op.create_index(
            "ix_growth_publishing_plans_org_id",
            "growth_publishing_plans",
            ["org_id"],
            unique=False,
        )
        op.create_index(
            "ix_growth_publishing_plans_scheduled_at",
            "growth_publishing_plans",
            ["scheduled_at"],
            unique=False,
        )
    if not sa.inspect(op.get_bind()).has_table("growth_campaigns"):
        op.create_table(
            "growth_campaigns",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column(
                "org_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column(
                "brand_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column("name", sa.String(length=160), nullable=False, primary_key=False),
            sa.Column(
                "objective", sa.String(length=600), nullable=False, primary_key=False
            ),
            sa.Column("created_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.ForeignKeyConstraint(
                ["org_id", "brand_id"], ["growth_brands.org_id", "growth_brands.id"]
            ),
            sa.ForeignKeyConstraint(["org_id"], ["growth_organizations.id"]),
        )
        op.create_index(
            "ix_growth_campaigns_org_id", "growth_campaigns", ["org_id"], unique=False
        )
    if not sa.inspect(op.get_bind()).has_table("growth_keywords"):
        op.create_table(
            "growth_keywords",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column(
                "org_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column(
                "brand_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column(
                "phrase", sa.String(length=200), nullable=False, primary_key=False
            ),
            sa.Column(
                "intent", sa.String(length=40), nullable=False, primary_key=False
            ),
            sa.Column(
                "source", sa.String(length=40), nullable=False, primary_key=False
            ),
            sa.ForeignKeyConstraint(["org_id"], ["growth_organizations.id"]),
            sa.UniqueConstraint("brand_id", "phrase"),
            sa.ForeignKeyConstraint(
                ["org_id", "brand_id"], ["growth_brands.org_id", "growth_brands.id"]
            ),
        )
        op.create_index(
            "ix_growth_keywords_org_id", "growth_keywords", ["org_id"], unique=False
        )
    if not sa.inspect(op.get_bind()).has_table("growth_ai_usage"):
        op.create_table(
            "growth_ai_usage",
            sa.Column("org_id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column("month", sa.String(length=7), nullable=False, primary_key=True),
            sa.Column("count", sa.Integer(), nullable=False, primary_key=False),
            sa.ForeignKeyConstraint(["org_id"], ["growth_organizations.id"]),
        )
    if not sa.inspect(op.get_bind()).has_table("growth_audit_logs"):
        op.create_table(
            "growth_audit_logs",
            sa.Column("id", sa.String(length=32), nullable=False, primary_key=True),
            sa.Column(
                "org_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column("user_id", sa.Integer(), nullable=False, primary_key=False),
            sa.Column(
                "action", sa.String(length=80), nullable=False, primary_key=False
            ),
            sa.Column(
                "resource_id", sa.String(length=32), nullable=False, primary_key=False
            ),
            sa.Column("created_at", sa.DateTime(), nullable=False, primary_key=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["org_id"], ["growth_organizations.id"]),
        )
        op.create_index(
            "ix_growth_audit_logs_org_id", "growth_audit_logs", ["org_id"], unique=False
        )


def downgrade():
    # Only this module’s records are removed. Existing CRM tables are untouched.
    if sa.inspect(op.get_bind()).has_table("growth_audit_logs"):
        op.drop_table("growth_audit_logs")
    if sa.inspect(op.get_bind()).has_table("growth_ai_usage"):
        op.drop_table("growth_ai_usage")
    if sa.inspect(op.get_bind()).has_table("growth_keywords"):
        op.drop_table("growth_keywords")
    if sa.inspect(op.get_bind()).has_table("growth_campaigns"):
        op.drop_table("growth_campaigns")
    if sa.inspect(op.get_bind()).has_table("growth_publishing_plans"):
        op.drop_table("growth_publishing_plans")
    if sa.inspect(op.get_bind()).has_table("growth_approvals"):
        op.drop_table("growth_approvals")
    if sa.inspect(op.get_bind()).has_table("growth_content_versions"):
        op.drop_table("growth_content_versions")
    if sa.inspect(op.get_bind()).has_table("growth_content"):
        op.drop_table("growth_content")
    if sa.inspect(op.get_bind()).has_table("growth_brands"):
        op.drop_table("growth_brands")
    if sa.inspect(op.get_bind()).has_table("growth_memberships"):
        op.drop_table("growth_memberships")
    if sa.inspect(op.get_bind()).has_table("growth_organizations"):
        op.drop_table("growth_organizations")
    if sa.inspect(op.get_bind()).has_table("growth_request_budgets"):
        op.drop_table("growth_request_budgets")
