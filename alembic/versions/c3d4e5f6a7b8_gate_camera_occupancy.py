"""gate camera occupancy: lot capacity/count, cv flag, gate events

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-11-29 23:07:33.408976

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, Sequence[str], None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('gate_events',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('lot_id', sa.String(), nullable=False),
    sa.Column('type', sa.Enum('entered', 'exited', name='gate_event_type'), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('confidence', sa.Float(), nullable=False),
    sa.Column('occupied_after', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['lot_id'], ['public_lots.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_gate_events_lot_id'), 'gate_events', ['lot_id'], unique=False)
    op.add_column('occupancy_snapshots', sa.Column('free_spots', sa.Integer(), nullable=True))
    op.add_column('public_lots', sa.Column('cv_enabled', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('public_lots', sa.Column('capacity', sa.Integer(), nullable=True))
    op.add_column('public_lots', sa.Column('occupied_count', sa.Integer(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('public_lots', 'occupied_count')
    op.drop_column('public_lots', 'capacity')
    op.drop_column('public_lots', 'cv_enabled')
    op.drop_column('occupancy_snapshots', 'free_spots')
    op.drop_index(op.f('ix_gate_events_lot_id'), table_name='gate_events')
    op.drop_table('gate_events')
    sa.Enum(name='gate_event_type').drop(op.get_bind(), checkfirst=True)
