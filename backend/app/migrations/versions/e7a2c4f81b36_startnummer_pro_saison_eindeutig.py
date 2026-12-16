"""Startnummer nur noch pro Saison eindeutig (uq_season_number), nicht mehr global

Revision ID: e7a2c4f81b36
Revises: d41f0b7c2e95
Create Date: 2026-12-16 15:00:00.000000

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = 'e7a2c4f81b36'
down_revision = 'd41f0b7c2e95'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('driver_number', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('uq_driver_number_number'), type_='unique')


def downgrade():
    with op.batch_alter_table('driver_number', schema=None) as batch_op:
        batch_op.create_unique_constraint(batch_op.f('uq_driver_number_number'), ['number'])
