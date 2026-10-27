"""Group angepasst ohne current_race und current_season

Revision ID: 6f895cb9c4ad
Revises: f6a53029caeb
Create Date: 2026-10-26 18:03:45.310317

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '6f895cb9c4ad'
down_revision = 'f6a53029caeb'
branch_labels = None
depends_on = None


naming_convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def upgrade():
    with op.batch_alter_table('group', schema=None, naming_convention=naming_convention) as batch_op:
        batch_op.drop_constraint('fk_group_currentSeason_season', type_='foreignkey')
        batch_op.drop_constraint('fk_group_currentRace_race', type_='foreignkey')
        batch_op.drop_column('currentSeason')
        batch_op.drop_column('currentRace')


def downgrade():
    with op.batch_alter_table('group', schema=None, naming_convention=naming_convention) as batch_op:
        batch_op.add_column(sa.Column('currentRace', sa.INTEGER(), nullable=True))
        batch_op.add_column(sa.Column('currentSeason', sa.INTEGER(), nullable=True))
        batch_op.create_foreign_key('fk_group_currentSeason_season', 'season', ['currentSeason'], ['id'])
        batch_op.create_foreign_key('fk_group_currentRace_race', 'race', ['currentRace'], ['id'])
