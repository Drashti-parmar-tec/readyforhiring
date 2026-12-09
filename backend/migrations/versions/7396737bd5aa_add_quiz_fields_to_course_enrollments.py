"""add quiz fields to course enrollments

Revision ID: 7396737bd5aa
Revises: b21227e1ecce
Create Date: 2026-11-09 21:31:15.527132
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7396737bd5aa"
down_revision: str | Sequence[str] | None = "b21227e1ecce"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add quiz storage columns to course enrollments."""
    op.add_column(
        "course_enrollments",
        sa.Column("quiz_content", sa.JSON(), nullable=True),
    )
    op.add_column(
        "course_enrollments",
        sa.Column("quiz_answers", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    """Remove quiz storage columns from course enrollments."""
    op.drop_column("course_enrollments", "quiz_answers")
    op.drop_column("course_enrollments", "quiz_content")
