"""User token_version: Passwortwechsel macht alte Logins ungültig

Revision ID: d41f0b7c2e95
Revises: f74622bf8881
Create Date: 2026-12-16 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd41f0b7c2e95'
down_revision = 'f74622bf8881'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.add_column(sa.Column('token_version', sa.Integer(), server_default='0', nullable=False))


def downgrade():
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_column('token_version')
