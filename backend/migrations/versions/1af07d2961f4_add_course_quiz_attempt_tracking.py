"""add course quiz attempt tracking

Revision ID: 1af07d2961f4
Revises: 7396737bd5aa
Create Date: 2026-11-09 22:10:55.078917
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1af07d2961f4"
down_revision: str | Sequence[str] | None = "7396737bd5aa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add quiz attempt tracking, initializing existing enrollments safely."""
    op.add_column(
        "course_enrollments",
        sa.Column(
            "quiz_attempts",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )
    op.add_column(
        "course_enrollments",
        sa.Column(
            "quiz_attempt_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )

    # Remove temporary database defaults after existing rows are populated.
    op.alter_column(
        "course_enrollments",
        "quiz_attempts",
        existing_type=sa.JSON(),
        server_default=None,
    )
    op.alter_column(
        "course_enrollments",
        "quiz_attempt_count",
        existing_type=sa.Integer(),
        server_default=None,
    )


def downgrade() -> None:
    """Remove quiz attempt tracking without touching unrelated tables."""
    op.drop_column("course_enrollments", "quiz_attempt_count")
    op.drop_column("course_enrollments", "quiz_attempts")
