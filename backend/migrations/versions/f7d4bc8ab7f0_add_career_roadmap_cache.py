"""add career roadmap cache"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f7d4bc8ab7f0"
down_revision: str | Sequence[str] | None = "52dcf2cd12be"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the career roadmap cache table."""

    op.create_table(
        "career_roadmaps",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("career_query", sa.String(length=150), nullable=False),
        sa.Column("career_query_key", sa.String(length=150), nullable=False),
        sa.Column("country_key", sa.String(length=100), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "career_query_key",
            "country_key",
            name="uq_career_roadmaps_user_query_country",
        ),
    )


def downgrade() -> None:
    """Remove only the career roadmap cache table."""

    op.drop_table("career_roadmaps")
