"""Remove persisted temporary audio paths.

Revision ID: 9b72a5e1d4f0
Revises: 5f31e2d4c8a1
Create Date: 2026-07-26
"""

from alembic import op
import sqlalchemy as sa


revision = "9b72a5e1d4f0"
down_revision = "5f31e2d4c8a1"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("analyses") as batch_op:
        batch_op.drop_column("audio_path")


def downgrade():
    with op.batch_alter_table("analyses") as batch_op:
        batch_op.add_column(
            sa.Column("audio_path", sa.String(length=1024), nullable=True)
        )
