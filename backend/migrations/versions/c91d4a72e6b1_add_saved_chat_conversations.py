
"""Add saved chat conversations and link chat messages.

Revision ID: c91d4a72e6b1
Revises: 4b77b341b5cc
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c91d4a72e6b1"
down_revision: str | Sequence[str] | None = "4b77b341b5cc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create conversations and link messages without deleting history."""
    op.create_table(
        "chat_conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_chat_conversations_user_id",
        "chat_conversations",
        ["user_id"],
    )
    op.create_index(
        "ix_chat_conversations_updated_at",
        "chat_conversations",
        ["updated_at"],
    )

    op.add_column(
        "chat_messages",
        sa.Column("conversation_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_chat_messages_conversation_id_chat_conversations",
        "chat_messages",
        "chat_conversations",
        ["conversation_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_chat_messages_conversation_id",
        "chat_messages",
        ["conversation_id"],
    )


def downgrade() -> None:
    """Remove conversation support while preserving original chat messages."""
    op.drop_index(
        "ix_chat_messages_conversation_id",
        table_name="chat_messages",
    )
    op.drop_constraint(
        "fk_chat_messages_conversation_id_chat_conversations",
        "chat_messages",
        type_="foreignkey",
    )
    op.drop_column("chat_messages", "conversation_id")

    op.drop_index(
        "ix_chat_conversations_updated_at",
        table_name="chat_conversations",
    )
    op.drop_index(
        "ix_chat_conversations_user_id",
        table_name="chat_conversations",
    )
    op.drop_table("chat_conversations")
