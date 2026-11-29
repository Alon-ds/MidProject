"""marketplace: quote driver, booking quote, overlap exclusion constraint

Revision ID: a1b2c3d4e5f6
Revises: 7c1d2e3f4a5b
Create Date: 2026-11-29 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = '7c1d2e3f4a5b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Quotes live 15 minutes; drop any pre-existing ones (no owner to backfill) before NOT NULL.
    op.execute("DELETE FROM quotes")
    op.add_column('quotes', sa.Column('driver_id', sa.UUID(), nullable=False))
    op.create_index(op.f('ix_quotes_driver_id'), 'quotes', ['driver_id'], unique=False)
    op.create_foreign_key('quotes_driver_id_fkey', 'quotes', 'users', ['driver_id'], ['id'])
    op.add_column('bookings', sa.Column('quote_id', sa.UUID(), nullable=True))
    op.create_index(op.f('ix_bookings_quote_id'), 'bookings', ['quote_id'], unique=False)
    op.create_foreign_key('bookings_quote_id_fkey', 'bookings', 'quotes', ['quote_id'], ['id'])
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute(
        "ALTER TABLE bookings ADD CONSTRAINT bookings_no_overlap EXCLUDE USING gist ("
        "listing_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) "
        "WHERE (status IN ('confirmed', 'in_use'))"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("ALTER TABLE bookings DROP CONSTRAINT bookings_no_overlap")
    op.drop_constraint('bookings_quote_id_fkey', 'bookings', type_='foreignkey')
    op.drop_index(op.f('ix_bookings_quote_id'), table_name='bookings')
    op.drop_column('bookings', 'quote_id')
    op.drop_constraint('quotes_driver_id_fkey', 'quotes', type_='foreignkey')
    op.drop_index(op.f('ix_quotes_driver_id'), table_name='quotes')
    op.drop_column('quotes', 'driver_id')
