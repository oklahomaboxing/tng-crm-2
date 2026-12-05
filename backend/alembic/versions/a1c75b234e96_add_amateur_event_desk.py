"""Isolated amateur event desk tables. Revision a1c75b234e96, revises e0b64a123d85."""

from alembic import op
import sqlalchemy as sa

revision = "a1c75b234e96"
down_revision = "e0b64a123d85"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "amateur_desk_club_invites",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "roster_id",
            sa.Integer(),
            sa.ForeignKey("amateur_rosters.id"),
            nullable=False,
        ),
        sa.Column("club", sa.String(160), nullable=False),
        sa.Column("coach", sa.String(160), nullable=False),
        sa.Column("contact", sa.String(254), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("token_cipher", sa.Text(), nullable=False),
        sa.Column("context_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
    )
    op.create_index(
        "ix_amateur_desk_club_invites_roster_id",
        "amateur_desk_club_invites",
        ["roster_id"],
    )
    op.create_table(
        "amateur_desk_registrations",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "invite_id",
            sa.Integer(),
            sa.ForeignKey("amateur_desk_club_invites.id"),
            nullable=False,
        ),
        sa.Column("request_key", sa.String(64), nullable=False, unique=True),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("issues", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "entry_id",
            sa.Integer(),
            sa.ForeignKey("amateur_roster_entries.id"),
            nullable=True,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_amateur_desk_registrations_invite_id",
        "amateur_desk_registrations",
        ["invite_id"],
    )
    op.create_table(
        "amateur_desk_bout_offers",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "roster_id",
            sa.Integer(),
            sa.ForeignKey("amateur_rosters.id"),
            nullable=False,
        ),
        sa.Column(
            "run_id",
            sa.Integer(),
            sa.ForeignKey("amateur_match_runs.id"),
            nullable=False,
        ),
        sa.Column(
            "red_entry_id",
            sa.Integer(),
            sa.ForeignKey("amateur_roster_entries.id"),
            nullable=False,
        ),
        sa.Column(
            "blue_entry_id",
            sa.Integer(),
            sa.ForeignKey("amateur_roster_entries.id"),
            nullable=False,
        ),
        sa.Column(
            "red_invite_id",
            sa.Integer(),
            sa.ForeignKey("amateur_desk_club_invites.id"),
            nullable=False,
        ),
        sa.Column(
            "blue_invite_id",
            sa.Integer(),
            sa.ForeignKey("amateur_desk_club_invites.id"),
            nullable=False,
        ),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("context_hash", sa.String(64), nullable=False),
        sa.Column("proposal", sa.JSON(), nullable=False),
        sa.Column("replies", sa.JSON(), nullable=False),
        sa.Column("approved", sa.Boolean(), nullable=False),
        sa.Column("withdrawn", sa.Boolean(), nullable=False),
        sa.Column("official_name", sa.String(160), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
    )
    op.create_index(
        "ix_amateur_desk_bout_offers_roster_id",
        "amateur_desk_bout_offers",
        ["roster_id"],
    )


def downgrade():
    op.drop_index(
        "ix_amateur_desk_bout_offers_roster_id", table_name="amateur_desk_bout_offers"
    )
    op.drop_table("amateur_desk_bout_offers")
    op.drop_index(
        "ix_amateur_desk_registrations_invite_id",
        table_name="amateur_desk_registrations",
    )
    op.drop_table("amateur_desk_registrations")
    op.drop_index(
        "ix_amateur_desk_club_invites_roster_id", table_name="amateur_desk_club_invites"
    )
    op.drop_table("amateur_desk_club_invites")
