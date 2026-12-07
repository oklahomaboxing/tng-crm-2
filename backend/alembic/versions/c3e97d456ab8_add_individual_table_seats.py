"""Separate numbered tables and independent seat tickets; preserves legacy group passes."""
from alembic import op
import sqlalchemy as sa
revision='c3e97d456ab8'
down_revision='b2d86c345fa7'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('event_table_stock',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('event_id',sa.Integer(),sa.ForeignKey('boxing_events.id'),nullable=False),
        sa.Column('table_number',sa.Integer(),nullable=False),
        sa.Column('ticket_type_id',sa.Integer(),sa.ForeignKey('event_ticket_types.id'),nullable=False,unique=True),
        sa.Column('seller_id',sa.Integer(),sa.ForeignKey('event_sellers.id'),nullable=False),
        sa.Column('batch_id',sa.Integer(),sa.ForeignKey('paper_ticket_batches.id'),nullable=False),
        sa.UniqueConstraint('event_id','table_number',name='uq_event_table_number'))
    op.create_index('ix_event_table_stock_event_id','event_table_stock',['event_id'])
    op.create_table('table_seat_assignments',
        sa.Column('paper_ticket_id',sa.Integer(),sa.ForeignKey('paper_tickets.id'),primary_key=True),
        sa.Column('table_stock_id',sa.Integer(),sa.ForeignKey('event_table_stock.id'),nullable=False),
        sa.Column('seat_number',sa.Integer(),nullable=False),
        sa.UniqueConstraint('table_stock_id','seat_number',name='uq_table_seat_number'))

def downgrade():
    op.drop_table('table_seat_assignments')
    op.drop_index('ix_event_table_stock_event_id',table_name='event_table_stock')
    op.drop_table('event_table_stock')
