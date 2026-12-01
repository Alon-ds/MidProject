"""Assign gate-camera management rights to a specific user.

Revision ID: a7c6d3e9f012
Revises: f6a7b8c9d0e1
"""

import sqlalchemy as sa
from alembic import op

revision = "a7c6d3e9f012"
down_revision = "f6a7b8c9d0e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "public_lots",
        sa.Column("gate_operator_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        "fk_public_lots_gate_operator_id_users",
        "public_lots",
        "users",
        ["gate_operator_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_public_lots_gate_operator_id_users",
        "public_lots",
        type_="foreignkey",
    )
    op.drop_column("public_lots", "gate_operator_id")
