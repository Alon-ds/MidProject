"""Add authenticated saved locations and routine enabled state."""

import sqlalchemy as sa

from alembic import op

revision = "c7d8e9f01234"
down_revision = "a7c6d3e9f012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "saved_locations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("key", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("address", sa.String(), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "key", name="uq_saved_locations_user_key"),
    )
    op.create_index("ix_saved_locations_user_id", "saved_locations", ["user_id"])
    op.add_column(
        "routines",
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("routines", "enabled")
    op.drop_index("ix_saved_locations_user_id", table_name="saved_locations")
    op.drop_table("saved_locations")
