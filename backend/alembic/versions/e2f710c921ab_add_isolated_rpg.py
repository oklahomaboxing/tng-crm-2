"""Add only isolated RPG tables; no alterations to operational gym tables.

Revision ID: e2f710c921ab
Revises: d5c9a7b1e204
"""
from alembic import op
from app.rpg.models import RPG_TABLES
revision='e2f710c921ab'
down_revision='d5c9a7b1e204'
branch_labels=None
depends_on=None
def upgrade():
    for table in RPG_TABLES:table.create(op.get_bind(),checkfirst=True)
def downgrade():
    # Explicit destructive rollback only for this isolated game's tables.
    for table in reversed(RPG_TABLES):table.drop(op.get_bind(),checkfirst=True)
