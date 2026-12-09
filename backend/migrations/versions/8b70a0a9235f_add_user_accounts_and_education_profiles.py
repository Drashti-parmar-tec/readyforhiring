"""Add user accounts and education profiles."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Revision identifiers.
revision: str = "8b70a0a9235f"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add account fields to existing users."""
    op.add_column(
        "users",
        sa.Column("full_name", sa.String(length=150), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("email", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("password_hash", sa.String(length=255), nullable=True),
    )
    op.create_index(
        op.f("ix_users_email"),
        "users",
        ["email"],
        unique=True,
    )


def downgrade() -> None:
    """Remove account fields from users."""
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_column("users", "password_hash")
    op.drop_column("users", "email")
    op.drop_column("users", "full_name")
