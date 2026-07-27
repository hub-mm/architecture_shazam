"""Repair core tables missing from the original migration history.

Revision ID: 5f31e2d4c8a1
Revises: 83a8ca080a70
Create Date: 2026-07-26
"""

from alembic import op
import sqlalchemy as sa


revision = "5f31e2d4c8a1"
down_revision = "83a8ca080a70"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())

    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("username", sa.String(length=64), nullable=False),
            sa.Column("email", sa.String(length=120), nullable=False),
            sa.Column("password_hash", sa.String(length=256), nullable=True),
            sa.Column(
                "role",
                sa.String(length=24),
                nullable=False,
                server_default="Normal",
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("email"),
            sa.UniqueConstraint("username"),
        )
        op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)
        op.create_index(
            op.f("ix_users_username"), "users", ["username"], unique=True
        )

    if "generated_images" not in tables:
        op.create_table(
            "generated_images",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("filename", sa.String(length=256), nullable=False),
            sa.Column("mime_type", sa.String(length=100), nullable=False),
            sa.Column("data", sa.LargeBinary(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.text("(CURRENT_TIMESTAMP)"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )


def downgrade():
    # This migration may adopt pre-existing tables, so dropping them here could
    # destroy legacy data. The original baseline migration owns fresh installs.
    pass
