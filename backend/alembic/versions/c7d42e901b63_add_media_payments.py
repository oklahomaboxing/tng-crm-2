"""Isolated paid media-pass checkout bindings.

Revision ID: c7d42e901b63
Revises: b8c41d6e092a
"""

from alembic import op
import sqlalchemy as sa

revision = "c7d42e901b63"
down_revision = "b8c41d6e092a"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "event_media_payments",
        sa.Column(
            "application_id",
            sa.Integer(),
            sa.ForeignKey("event_media_applications.id"),
            primary_key=True,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("total_cents", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(30), nullable=False),
        sa.Column("checkout_id", sa.String(255), unique=True),
        sa.Column("checkout_url", sa.Text()),
        sa.Column("payment_id", sa.String(255), unique=True),
        sa.Column("paid_at", sa.DateTime()),
        sa.Column(
            "order_id", sa.Integer(), sa.ForeignKey("ticket_orders.id"), unique=True
        ),
    )


def downgrade():
    op.drop_table("event_media_payments")
