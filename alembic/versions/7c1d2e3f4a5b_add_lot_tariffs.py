"""add lot tariffs

Revision ID: 7c1d2e3f4a5b
Revises: 45fdc0add09e
Create Date: 2026-11-29 19:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7c1d2e3f4a5b'
down_revision: Union[str, Sequence[str], None] = '45fdc0add09e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('public_lots', sa.Column('tariff_day', sa.Float(), nullable=True))
    op.add_column('public_lots', sa.Column('tariff_night', sa.Float(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('public_lots', 'tariff_night')
    op.drop_column('public_lots', 'tariff_day')
