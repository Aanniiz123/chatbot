"""Create users and chat_threads for authenticated chats.

Revision ID: 002_users_chat_threads
Revises: b2ec217970b1
Create Date: 2026-12-09

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002_users_chat_threads"
down_revision: Union[str, Sequence[str], None] = "b2ec217970b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    users_is_legacy = False
    if "users" in tables:
        columns = {column["name"] for column in inspector.get_columns("users")}
        users_is_legacy = "password_hash" not in columns

    if users_is_legacy:
        if "chat_threads" in tables:
            op.drop_index(
                "ix_chat_threads_user_id_created_at",
                table_name="chat_threads",
                if_exists=True,
            )
            op.drop_table("chat_threads")
            tables.discard("chat_threads")
        op.drop_table("users")
        tables.discard("users")

    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("email", sa.String(length=320), nullable=False),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column("display_name", sa.String(length=255), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("email", name="uq_users_email"),
        )

    if "chat_threads" not in tables:
        op.create_table(
            "chat_threads",
            sa.Column("session_id", sa.String(length=255), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("session_id"),
        )
        op.create_index(
            "ix_chat_threads_user_id_created_at",
            "chat_threads",
            ["user_id", "created_at"],
            unique=False,
        )


def downgrade() -> None:
    op.drop_index(
        "ix_chat_threads_user_id_created_at",
        table_name="chat_threads",
        if_exists=True,
    )
    op.drop_table("chat_threads")
    op.drop_table("users")
