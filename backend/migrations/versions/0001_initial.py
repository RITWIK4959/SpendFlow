"""Initial SpendFlow schema."""
from alembic import op
import sqlalchemy as sa
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('users', sa.Column('id',sa.Integer,primary_key=True),sa.Column('email',sa.String(255),nullable=False,unique=True),sa.Column('password_hash',sa.String(255),nullable=False))
    op.create_table('budgets',sa.Column('id',sa.Integer,primary_key=True),sa.Column('department',sa.String(100),nullable=False,unique=True),sa.Column('allocated',sa.Numeric(16,2),nullable=False))
    op.create_table('purchases',sa.Column('id',sa.Integer,primary_key=True),sa.Column('title',sa.String(200),nullable=False),sa.Column('department',sa.String(100),nullable=False),sa.Column('vendor',sa.String(200),nullable=False),sa.Column('requester',sa.String(120),nullable=False),sa.Column('justification',sa.Text,nullable=False),sa.Column('priority',sa.String(10),nullable=False),sa.Column('required_date',sa.String(10),nullable=False),sa.Column('items_json',sa.Text,nullable=False),sa.Column('total',sa.Numeric(16,2),nullable=False),sa.Column('status',sa.String(20),nullable=False),sa.Column('source',sa.String(20),nullable=False),sa.Column('rejection_reason',sa.Text,nullable=False),sa.Column('created_at',sa.DateTime,nullable=False),sa.Column('updated_at',sa.DateTime,nullable=False))
    op.create_table('audit',sa.Column('id',sa.Integer,primary_key=True),sa.Column('purchase_id',sa.Integer,nullable=True),sa.Column('action',sa.String(100),nullable=False),sa.Column('actor',sa.String(100),nullable=False),sa.Column('created_at',sa.DateTime,nullable=False))
def downgrade():
    for table in ('audit','purchases','budgets','users'): op.drop_table(table)
