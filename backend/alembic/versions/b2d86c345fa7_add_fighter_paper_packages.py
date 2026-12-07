"""Fighter net-target allocations and central eight-seat table stock."""
from alembic import op
import sqlalchemy as sa
revision='b2d86c345fa7'
down_revision='a1c75b234e96'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('fighter_paper_packages',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('event_id',sa.Integer(),sa.ForeignKey('boxing_events.id'),nullable=False),
        sa.Column('seller_id',sa.Integer(),sa.ForeignKey('event_sellers.id'),nullable=False),
        sa.Column('target_net_cents',sa.Integer(),nullable=False),
        sa.Column('batch_ids_json',sa.Text(),nullable=False),
        sa.Column('request_key',sa.String(36),nullable=False,unique=True),
        sa.Column('plan_json',sa.Text(),nullable=False),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.UniqueConstraint('event_id','seller_id',name='uq_fighter_paper_package_seller'))
    op.create_index('ix_fighter_paper_packages_event_id','fighter_paper_packages',['event_id'])
    op.create_table('central_table_stock',
        sa.Column('event_id',sa.Integer(),sa.ForeignKey('boxing_events.id'),primary_key=True),
        sa.Column('ticket_type_id',sa.Integer(),sa.ForeignKey('event_ticket_types.id'),nullable=False,unique=True),
        sa.Column('seller_id',sa.Integer(),sa.ForeignKey('event_sellers.id'),nullable=False),
        sa.Column('batch_id',sa.Integer(),sa.ForeignKey('paper_ticket_batches.id'),nullable=False),
        sa.Column('table_count',sa.Integer(),nullable=False),
        sa.Column('seats_per_table',sa.Integer(),nullable=False))

def downgrade():
    op.drop_table('central_table_stock')
    op.drop_index('ix_fighter_paper_packages_event_id',table_name='fighter_paper_packages')
    op.drop_table('fighter_paper_packages')
