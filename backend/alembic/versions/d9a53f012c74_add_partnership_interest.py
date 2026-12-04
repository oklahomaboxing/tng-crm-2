"""Draft-first public sponsor/vendor inquiries.
Revision ID: d9a53f012c74
Revises: c7d42e901b63
"""

from alembic import op
import sqlalchemy as sa

revision = "d9a53f012c74"
down_revision = "c7d42e901b63"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "event_partnership_campaigns",
        sa.Column(
            "event_id",
            sa.Integer(),
            sa.ForeignKey("boxing_events.id"),
            primary_key=True,
        ),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("intro", sa.Text(), nullable=False),
        sa.Column("vendor_price_cents", sa.Integer(), nullable=False),
        sa.Column("vendor_details", sa.Text(), nullable=False),
        sa.Column("portfolio_json", sa.Text(), nullable=False),
        sa.Column("published", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("approved_at", sa.DateTime()),
    )
    op.create_table(
        "event_partnership_leads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "event_id", sa.Integer(), sa.ForeignKey("boxing_events.id"), nullable=False
        ),
        sa.Column("request_key", sa.String(100), nullable=False, unique=True),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("business_name", sa.String(200), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(40), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("package_id", sa.String(30), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("campaign_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_event_partnership_leads_event_id", "event_partnership_leads", ["event_id"]
    )


def downgrade():
    op.drop_index(
        "ix_event_partnership_leads_event_id", table_name="event_partnership_leads"
    )
    op.drop_table("event_partnership_leads")
    op.drop_table("event_partnership_campaigns")
