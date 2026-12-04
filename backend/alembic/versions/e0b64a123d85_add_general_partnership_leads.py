"""Owner-approved company-wide sponsor/vendor inquiries.
Revision ID: e0b64a123d85
Revises: d9a53f012c74
"""

from alembic import op
import sqlalchemy as sa

revision = "e0b64a123d85"
down_revision = "d9a53f012c74"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "general_partnership_leads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "event_id", sa.Integer(), sa.ForeignKey("boxing_events.id"), nullable=True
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
        "ix_general_partnership_leads_event_id",
        "general_partnership_leads",
        ["event_id"],
    )


def downgrade():
    op.drop_index(
        "ix_general_partnership_leads_event_id", table_name="general_partnership_leads"
    )
    op.drop_table("general_partnership_leads")
